from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

from .common import RescueKitError, format_bytes
from .manager import (
    apply_profile,
    check_updates,
    configure_logging,
    initialize,
    install_one,
    import_one,
    list_components,
    load_for_volume,
    storage_plan,
    update_one,
    verify_component,
    write_inventory,
)
from .manifest import load_manifest
from .storage import format_plan
from .usb import as_json, discover_storage
from .ventoy import build_config, write_ventoy_files


def _component_list(raw: str | None) -> list[str] | None:
    if raw is None:
        return None
    return [item.strip() for item in raw.split(",") if item.strip()]


def _gb_to_bytes(value: float | None) -> int | None:
    return int(value * 1_000_000_000) if value is not None else None


def _add_root(parser: argparse.ArgumentParser, *, required: bool = True) -> None:
    parser.add_argument(
        "--root",
        type=Path,
        required=required,
        help="Mounted Ventoy data-partition path (never a raw disk identifier).",
    )


def _parser() -> argparse.ArgumentParser:
    profile_choices = tuple(load_manifest()["profiles"])
    parser = argparse.ArgumentParser(
        prog="rescuekit",
        description="Manage verified rescue media on an already-mounted Ventoy data partition.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Create the directory tree and Ventoy config.")
    _add_root(init_parser)
    init_parser.add_argument("--profile", choices=profile_choices, default="standard")
    init_parser.add_argument("--dry-run", action="store_true")
    init_parser.add_argument(
        "--replace-config",
        action="store_true",
        help="Back up and replace an existing custom Ventoy config/theme.",
    )

    scan_parser = subparsers.add_parser("scan", help="Read-only discovery of USB storage and filesystems.")
    scan_parser.add_argument("--json", action="store_true", dest="as_json")

    components_parser = subparsers.add_parser("components", help="List components in the verified catalog.")
    components_parser.add_argument("--json", action="store_true", dest="as_json")

    plan_parser = subparsers.add_parser("plan", help="Estimate storage before copying or downloading.")
    plan_parser.add_argument("--profile", choices=profile_choices, default="standard")
    plan_parser.add_argument("--root", type=Path, help="Use live free-space information from this mounted volume.")
    plan_parser.add_argument("--capacity-gb", type=float, help="Capacity assumption when --root is omitted.")
    plan_parser.add_argument("--free-gb", type=float, help="Current free-space assumption when --root is omitted.")
    plan_parser.add_argument("--components", help="Comma-separated component IDs for the custom profile.")
    plan_parser.add_argument("--json", action="store_true", dest="as_json")

    download_parser = subparsers.add_parser("download", help="Download and verify one catalog component.")
    _add_root(download_parser)
    download_parser.add_argument("component")
    download_parser.add_argument("--profile", choices=profile_choices, help="Use this profile's storage reserve.")
    download_parser.add_argument("--dry-run", action="store_true")
    download_parser.add_argument("--force", action="store_true", help="Re-download the current manifest version.")
    download_parser.add_argument("--allow-risky", action="store_true", help="Acknowledge catalog risk notes.")

    update_parser = subparsers.add_parser("update", help="Check and update one component from its official source.")
    _add_root(update_parser)
    update_parser.add_argument("component")
    update_parser.add_argument("--profile", choices=profile_choices, help="Use this profile's storage reserve.")
    update_parser.add_argument("--dry-run", action="store_true")
    update_parser.add_argument("--allow-risky", action="store_true")

    import_parser = subparsers.add_parser("import", help="Import a manually downloaded official component.")
    _add_root(import_parser)
    import_parser.add_argument("component")
    import_parser.add_argument("file", type=Path)
    import_parser.add_argument("--profile", choices=profile_choices, help="Use this profile's storage reserve.")
    import_parser.add_argument("--dry-run", action="store_true")
    import_parser.add_argument("--allow-risky", action="store_true")

    profile_parser = subparsers.add_parser("install-profile", help="Install a profile's downloadable components.")
    _add_root(profile_parser)
    profile_parser.add_argument("--profile", choices=profile_choices, default="standard")
    profile_parser.add_argument("--components", help="Comma-separated IDs for the custom profile.")
    profile_parser.add_argument("--dry-run", action="store_true")
    profile_parser.add_argument("--allow-risky", action="store_true")

    config_parser = subparsers.add_parser("config", help="Generate the supported Ventoy JSON and theme.")
    _add_root(config_parser)
    config_parser.add_argument("--dry-run", action="store_true")
    config_parser.add_argument(
        "--replace-existing",
        action="store_true",
        help="Back up and replace user-edited Ventoy config/theme files.",
    )

    inventory_parser = subparsers.add_parser("inventory", help="Verify installed payloads and write an inventory.")
    _add_root(inventory_parser)
    inventory_parser.add_argument("--json", action="store_true", dest="as_json")

    verify_parser = subparsers.add_parser("verify", help="Re-hash one installed component.")
    _add_root(verify_parser)
    verify_parser.add_argument("component")
    verify_parser.add_argument("--json", action="store_true", dest="as_json")

    updates_parser = subparsers.add_parser("check-updates", help="Compare catalog versions with official release pages.")
    updates_parser.add_argument("--root", type=Path, help="Read the installed manifest from this mounted volume.")
    updates_parser.add_argument("--dry-run", action="store_true", help="List release sources without network access.")
    updates_parser.add_argument("--json", action="store_true", dest="as_json")

    return parser


def _print_device_inventory(devices: list[Any]) -> None:
    if not devices:
        print("No removable or USB storage devices were discovered.")
    for device in devices:
        print(
            f"{device.device} | {device.model or 'Unknown model'} | "
            f"{device.transport or 'Unknown transport'} | "
            f"{format_bytes(device.size_bytes) if device.size_bytes is not None else 'Unknown size'}"
        )
        for partition in device.partitions:
            ventoy = " | Ventoy detected" if partition.ventoy_detected else ""
            fields = [
                partition.device or "partition",
                partition.filesystem or "unknown filesystem",
                partition.label or "no label",
                partition.mountpoint or "not mounted",
                format_bytes(partition.size_bytes) if partition.size_bytes is not None else "unknown size",
            ]
            print("  " + " | ".join(fields) + ventoy)
    print("Discovery is read-only; reported device identifiers are informational only.")


def _print_components() -> None:
    for component in list_components():
        flags = []
        if component["manual"]:
            flags.append("manual import")
        if component["risk_acknowledgement_required"]:
            flags.append("risk acknowledgement")
        if component["status"] != "supported":
            flags.append(component["status"])
        suffix = f" ({'; '.join(flags)})" if flags else ""
        print(
            f"{component['id']:<22} {component['version']:<10} "
            f"{component['category']:<32} {component['name']}{suffix}"
        )


def _print_updates(results: list[dict[str, Any]]) -> None:
    for result in results:
        latest = result.get("latest") or "not checked"
        message = (
            f"{result['id']:<22} catalog={result['catalog'] or 'unknown':<10} "
            f"latest={latest:<12} {result['status']}"
        )
        if result.get("error"):
            message += f" — {result['error']}"
        print(message)


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "scan":
            devices = discover_storage()
            if args.as_json:
                print(json.dumps(as_json(devices), indent=2))
            else:
                _print_device_inventory(devices)
            return 0

        if args.command == "components":
            components = list_components()
            if args.as_json:
                print(json.dumps(components, indent=2))
            else:
                _print_components()
            return 0

        if args.command == "init":
            if args.dry_run:
                configure_logging(args.root, dry_run=True)
            else:
                logging.basicConfig(
                    level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s",
                    handlers=[logging.StreamHandler(sys.stderr)],
                    force=True,
                )
            initialize(
                args.root,
                args.profile,
                dry_run=args.dry_run,
                replace_config=args.replace_config,
            )
            if not args.dry_run:
                configure_logging(args.root)
                logging.info("Initialization completed; subsequent actions will be logged to the USB.")
            return 0

        if args.command == "plan":
            plan = storage_plan(
                args.profile,
                root=args.root,
                capacity_bytes=_gb_to_bytes(args.capacity_gb),
                free_bytes=_gb_to_bytes(args.free_gb),
                selected=_component_list(args.components),
            )
            if args.as_json:
                print(json.dumps(plan.as_dict(), indent=2))
            else:
                print(format_plan(plan))
            return 0 if plan.fits else 2

        if args.command == "download":
            install_one(
                args.root,
                args.component,
                profile=args.profile,
                dry_run=args.dry_run,
                allow_risky=args.allow_risky,
                force=args.force,
            )
            return 0

        if args.command == "update":
            update_one(
                args.root,
                args.component,
                profile=args.profile,
                dry_run=args.dry_run,
                allow_risky=args.allow_risky,
            )
            return 0

        if args.command == "import":
            import_one(
                args.root,
                args.component,
                args.file,
                profile=args.profile,
                dry_run=args.dry_run,
                allow_risky=args.allow_risky,
            )
            return 0

        if args.command == "install-profile":
            plan, manual = apply_profile(
                args.root,
                args.profile,
                selected=_component_list(args.components),
                dry_run=args.dry_run,
                allow_risky=args.allow_risky,
            )
            print(format_plan(plan))
            if manual:
                print("Manual imports still required: " + ", ".join(manual))
            return 0

        if args.command == "config":
            volume_root = args.root.expanduser().resolve(strict=True)
            _, manifest, _ = load_for_volume(volume_root)
            paths = write_ventoy_files(
                manifest,
                volume_root,
                dry_run=args.dry_run,
                replace_existing=args.replace_existing,
            )
            if args.dry_run:
                config = build_config(manifest, volume_root)
                print(json.dumps(config, indent=2))
                print("Would write:")
                for path in paths:
                    print(f"  {path}")
            else:
                print(f"Ventoy configuration generated for {toolkit_root}.")
            return 0

        if args.command == "inventory":
            volume_root = args.root.expanduser().resolve(strict=True)
            toolkit_root, manifest, _ = load_for_volume(volume_root)
            result = write_inventory(volume_root, toolkit_root, manifest)
            if args.as_json:
                print(json.dumps(result, indent=2))
            else:
                for item in result["components"]:
                    print(
                        f"{item['id']:<22} {item['status']:<20} "
                        f"{item['current_installed_version'] or '—':<10} {item['path'] or ''}"
                    )
                if result["unmanaged_media"]:
                    print(f"Unmanaged bootable files: {len(result['unmanaged_media'])}")
            return 0

        if args.command == "verify":
            result = verify_component(args.root, args.component)
            if args.as_json:
                print(json.dumps(result, indent=2))
            else:
                print(
                    f"{result['component_id']}: "
                    f"{'verified' if result['verified'] else 'MISMATCH'} "
                    f"({result['path']})"
                )
            return 0 if result["verified"] else 2

        if args.command == "check-updates":
            if args.root:
                _, manifest, _ = load_for_volume(args.root.expanduser().resolve(strict=True))
            else:
                manifest = load_manifest()
            results = check_updates(manifest, dry_run=args.dry_run)
            if args.as_json:
                print(json.dumps(results, indent=2))
            else:
                _print_updates(results)
            if any(item["status"] == "update_available" for item in results):
                print(
                    "Release changes do not rewrite pinned URLs or hashes. Review official metadata, "
                    "then update the manifest before installing a newer version."
                )
            return 0

        raise RescueKitError(f"Unsupported command: {args.command}")
    except (RescueKitError, OSError, ValueError) as exc:
        logging.error("%s", exc)
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
