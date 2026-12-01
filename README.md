# Universal Windows and Linux Rescue Toolkit

An extensible, Ventoy-based boot toolkit for Windows and Linux installation, recovery, diagnostics, backup, and authorized network troubleshooting.

The repository includes a Python CLI, a JSON component manifest with an editor-friendly JSON Schema, safe storage planning, read-only USB discovery, resumable verified downloads, individual updates, Ventoy menu generation, tests, and offline field documentation.

No image or utility binary is bundled in this source repository.

The manager never formats or repartitions a drive, installs Ventoy, selects a raw disk for writing, or executes a downloaded file.

## Design summary

- Ventoy boots the selected ISO, WIM, IMG, VHD, and EFI files from its data partition.
- The data partition is intended to remain exFAT for native macOS, Windows, and Linux read/write support.
- The manager runs on macOS, Linux, or Windows, but bootable payloads target Intel/AMD x86_64 PCs; native macOS boot and recovery are out of scope.
- Media and portable utilities live under `/UniversalRescue/`.
- Ventoy's supported plugin configuration lives at `/ventoy/ventoy.json` at the data-partition root.
- A generated baseline Ventoy configuration and theme are also included in this repository's `/ventoy/` directory.
- JSON is the source of truth for component metadata, checksums, versions, profiles, provenance, and installed payloads.
- `manifest.schema.json` provides editor validation and completion without adding a runtime dependency.
- Python 3.10 or newer is required, and the manager uses only the standard library.
- Project code and documentation are licensed under Apache License 2.0; downloaded operating-system images and utilities retain their publishers' licenses.
- GnuPG is required for components whose manifest configures a signed checksum or artifact.
- Capacity profiles can set their own reserve, while the 64 GB profile and general-purpose operations preserve the original 8 GB reserve.

## Current component profiles

The catalog records official versions checked on 2026-12-01, and every version, checksum, size, URL, and license must be refreshed when the upstream project changes.

| Profile | Contents | Planned payload and reserve |
| --- | --- | ---: |
| Essential | SystemRescue and Memtest86+ for core offline recovery. | About 1.57 GB; uses the default 8 GB reserve. |
| Standard (default) | Essential, Rescuezilla, and portable Windows TestDisk/PhotoRec. | About 3.49 GB; uses the default 8 GB reserve. |
| Developer | Standard, the Linux TestDisk/PhotoRec archive, and optional Super Grub2 Disk. | About 3.69 GB; uses the default 8 GB reserve. |
| 8 GB USB | Standard, Linux Mint Xfce, and legacy BIOS UBCD. | About 7.49 GB payload; 256 MB reserve. |
| 16 GB USB | Standard, Linux Mint Xfce, and Windows 11 x64 installation media. | About 15.19 GB payload; 512 MB reserve. |
| 64 GB USB | 16 GB contents plus UBCD, Clonezilla, Fedora, Pop!_OS, NixOS, Zorin Lite, Kali, and Linux TestDisk/PhotoRec. | About 40.37 GB payload; 8 GB reserve. |
| Custom | Explicitly selected manifest component IDs. | Calculated from the selected component budgets. |

These are planning ceilings, not measured USB writes.

The manager reads the real free space from the mounted volume before an operation.

Archive installs are budgeted for both the compressed download and extracted payload to coexist during verification.

The tool-focused profiles keep OS images out of Essential, Standard, and Developer; the capacity profiles preselect a small set of installers, and Custom lets users choose different ones.

The 8 GB, 16 GB, and 64 GB profiles are nominal USB capacity targets, not fixed payload sizes.

The 8 GB tier uses a 256 MB reserve and the 16 GB tier uses a 512 MB reserve because an 8 GB reserve cannot fit on those drives.

The 64 GB tier keeps the original 8 GB reserve.

The 16 GB payload is close to the drive's limit, so the measured free-space plan is authoritative and may reject a smaller-than-expected partition.

The 16 GB profile leaves out UBCD because that legacy image would push the Windows installer set past the planned reserve; UBCD returns in the 64 GB profile.

After `init --profile <capacity>`, direct downloads, updates, and imports inherit that active profile's reserve; pass `--profile` to override it explicitly.

The 64 GB payload estimate includes the legacy BIOS-only UBCD image and both Pop!_OS graphics variants; remove unneeded components with a Custom profile.

Place a manually downloaded ISO in the matching `Operating_Systems/` folder, or use its manifest component if you want the manager to verify it.

Windows 11 uses Microsoft's official consumer download page and a manual import because its download URLs expire and the current hash is language-specific.

Hiren's BootCD PE is excluded from managed installation because its current release is from March 2024, its bundled-app licenses have not been individually audited, and its USB guide tells users to ignore a revoked UEFI bootloader warning.

Do not ignore a revoked bootloader warning or disable Secure Boot to force an image to boot.

For a current custom Windows PE, build locally on Windows with Microsoft's ADK and matching WinPE add-on rather than redistributing a third-party bundle.

MediCat is not included in the default profiles because the published v21.12 archive is large and overlaps with maintained standalone recovery images.

Fedora Workstation 45 and both Pop!_OS 26.04 LTS x86_64 images are included in the 64 GB profile with official checksum verification.

Pop!_OS requires Secure Boot to be disabled, and its generic and NVIDIA images target different GPU classes.

## Prerequisites

- Python 3.10 or newer on macOS, Linux, or Windows.
- An already-installed Ventoy USB drive with a mounted exFAT data partition.
- GnuPG for SystemRescue, Linux Mint, Clonezilla, and Fedora signature verification.
- A network connection for automatic downloads and release checks.
- A separate backup destination for recovered files or disk images.

The CLI can discover removable storage and filesystem information, but it does not mount volumes.

Use Finder, File Explorer, or the host operating system's supported mount workflow to mount the intended Ventoy partition.

Install GnuPG from the operating system's package source or the [official GnuPG downloads page](https://gnupg.org/download/); signed components fail closed if `gpg` is unavailable.

## Install Ventoy manually

Download Ventoy from the [official Ventoy download page](https://www.ventoy.net/en/download.html) and verify its published SHA-256 value.

Use Ventoy's official Windows interface or Linux management workflow to install it.

A first Ventoy installation formats the selected disk and erases its data, so select the USB drive manually and confirm that it contains no needed data.

Do not use the manager in this repository to install Ventoy.

Enable Ventoy's official Secure Boot support option during installation if Secure Boot is required on the target computers.

Ventoy documents nondestructive updates that preserve files on its first partition, but users should still back up important USB contents first.

Ventoy supports exFAT and both legacy BIOS and UEFI boot, while Secure Boot depends on firmware enrollment and individual image compatibility.

Read Ventoy's [Secure Boot notes](https://www.ventoy.net/en/doc_secure.html) and verify each image on representative hardware.

The generated `VTOY_SECURE_BOOT_POLICY` setting follows Secure Boot policy instead of Ventoy's default bypass policy.

The generated Windows settings explicitly leave hardware checks and online-account requirements unchanged.

## Initialize a mounted Ventoy data partition

First inspect candidate USB devices and filesystems without changing them:

```sh
python3 -m rescuekit scan
```

On macOS, use the mount path shown in Finder or `diskutil`, such as `/Volumes/Ventoy`.

On Linux, use the mounted partition path shown by `lsblk`, such as `/media/user/Ventoy`.

On Windows, use the mounted drive root, such as `E:\`.

Run the examples from the repository checkout.

On Windows, use `py -3 -m rescuekit` in place of `python3 -m rescuekit` when the Python launcher is installed.

Preview initialization and the selected profile:

```sh
python3 -m rescuekit init --root "/Volumes/Ventoy" --profile standard --dry-run
```

Create the directories and Ventoy configuration without formatting or repartitioning:

```sh
python3 -m rescuekit init --root "/Volumes/Ventoy" --profile standard
```

The mounted directory must already exist.

The command creates `/UniversalRescue/` and `/ventoy/` below that mount point.

If Ventoy is not detected, the command warns but does not install it.

If a pre-existing custom `ventoy.json` or theme differs from the manager's last generated version, initialization refuses to replace it.

Use `--replace-config` only after reviewing the existing settings; the manager first writes a timestamped backup beside the existing file.

## Plan and install components

Show the 8 GB, 16 GB, or 64 GB profile's capacity-targeted plan:

```sh
python3 -m rescuekit plan --profile 8gb
python3 -m rescuekit plan --profile 16gb
python3 -m rescuekit plan --profile 64gb
```

Use `--root` to plan against the actual free space on a mounted Ventoy volume before installing.

Use the actual mounted volume for a live free-space plan:

```sh
python3 -m rescuekit plan --profile standard --root "/Volumes/Ventoy"
```

Preview an individual component download:

```sh
python3 -m rescuekit download systemrescue --root "/Volumes/Ventoy" --dry-run
```

Download, verify, and install one component:

```sh
python3 -m rescuekit download systemrescue --root "/Volumes/Ventoy"
```

Install the downloadable parts of a profile after confirming its storage plan:

```sh
python3 -m rescuekit install-profile --profile standard --root "/Volumes/Ventoy"
```

The capacity profiles include selected OS images, while Essential, Standard, and Developer remain tool-focused.

Use `rescuekit download <os-component-id>` for configured Linux images, or use the documented manual import for Windows 11.

The Developer profile includes Super Grub2 Disk and requires explicit acknowledgement with `--allow-risky` because its selected classic ISO is not Secure Boot compatible.

The 64 GB profile includes Kali Linux and also requires explicit acknowledgement with `--allow-risky`.

For example, the 64 GB tier can be installed with:

```sh
python3 -m rescuekit install-profile --profile 64gb --root "/Volumes/Ventoy" --allow-risky
```

`--allow-risky` does not change firmware settings or bypass Secure Boot.

Kali is included in the 64 GB profile and must only be used for systems and networks the operator is authorized to assess.

Use `python3 -m rescuekit components` to list valid component IDs.

To import Windows 11 manually after installing the 16 GB profile, pass the profile so the importer uses its 512 MB reserve:

```sh
python3 -m rescuekit import --root "/Volumes/Ventoy" --profile 16gb windows-11-x64 ~/Downloads/Windows11_26H2_English_x64.iso
```

UBCD is also a manual import in the 8 GB and 64 GB profiles; use the matching profile so the importer applies its reserve.

```sh
python3 -m rescuekit import --root "/Volumes/Ventoy" --profile 8gb ubcd ~/Downloads/ubcd539.iso
```

The 64 GB profile also needs manual imports for Clonezilla, UBCD, Fedora Workstation, and both Pop!_OS images.

The importer checks the pinned SHA-256 for each manual component and verifies the configured Clonezilla or Fedora signing metadata before publishing those images.

## Windows 11 media import

Download the English x64 ISO from Microsoft's [official Windows 11 download page](https://www.microsoft.com/en-us/software-download/windows11).

Compare its SHA-256 with the English 64-bit value shown by Microsoft for the currently selected release.

Import only after the manifest's version and hash have been updated to match the current Microsoft page:

```sh
python3 -m rescuekit import --root "/Volumes/Ventoy" --profile 16gb windows-11-x64 ~/Downloads/Windows11_26H2_English_x64.iso
```

The current catalog value is for the English x64 Windows 11 26H2 ISO.

If Microsoft publishes a new release, language, filename, or hash, update the manifest from its official page before importing.

The ISO does not grant a Windows license or activation.

## Updating and release checks

Check current upstream release pages without changing files:

```sh
python3 -m rescuekit check-updates
```

Check using the on-drive manifest:

```sh
python3 -m rescuekit check-updates --root "/Volumes/Ventoy"
```

Update one component:

```sh
python3 -m rescuekit update rescuezilla --root "/Volumes/Ventoy"
```

For Rescuezilla, the updater resolves a stable GitHub release asset only when its name matches the manifest's explicit pattern and the API publishes a SHA-256 digest.

SystemRescue, Memtest86+, Linux Mint Xfce, NixOS graphical, and TestDisk/PhotoRec use manifest-pinned versioned URL templates and official checksum metadata.

For Zorin Lite, Kali Live, Super Grub2 Disk, and manual Windows media, a newer upstream release is reported but does not silently rewrite the source URL or digest.

Review the official release, exact architecture, asset name, checksum/signature, size, license, and compatibility before editing the component entry in `manifest.json`.

Then run `rescuekit update <component-id>` to install the reviewed manifest version.

Previous managed versions are removed only after the new payload is verified and the manifest is successfully updated.

An existing unrelated file at the target path is never overwritten.

Interrupted `.part` downloads in `UniversalRescue/.staging/` are resumed when the server supports HTTP range requests.

## Inventory and Ventoy menu

Verify the installed inventory and write an offline JSON report:

```sh
python3 -m rescuekit inventory --root "/Volumes/Ventoy"
```

Re-hash one installed component:

```sh
python3 -m rescuekit verify systemrescue --root "/Volumes/Ventoy"
```

Regenerate the supported Ventoy configuration and theme:

```sh
python3 -m rescuekit config --root "/Volumes/Ventoy"
```

Use `--replace-existing` to replace a user-edited Ventoy configuration or theme after the manager preserves a timestamped backup.

The generated menu uses documented Ventoy theme, menu-alias, and tree-view settings.

Image discovery includes the full partition by default, so pre-existing root-level images remain visible.

Set `ventoy.search_root` in the manifest only if you intentionally want to hide images outside that path.

The generated control settings enforce Ventoy's Secure Boot policy and explicitly disable its Windows 11 hardware-check and online-account bypass options.

Optional `image_list` or `image_blacklist` filters can be set in the on-drive manifest, but Ventoy does not allow both at once.

Any `image_list` or `image_blacklist` paths must begin with `/UniversalRescue/`, contain no spaces, and use ASCII characters as required by Ventoy.

For an ISO with a documented boot workaround, the manifest can carry Ventoy's official `conf_replace`, `conf_replace_legacy`, or `conf_replace_uefi` entries.

The manager validates replacement paths and Ventoy's 2 MB size limit but does not inspect or execute replacement bootloader commands.

Only add a replacement file after reviewing the original ISO path and the official distribution-specific boot instructions.

Optional persistence entries can be added to the manifest's `ventoy.persistence` array only after creating and validating a compatible backend image using Ventoy's documented procedure.

The manager does not create persistence images or assume that persistence works for an untested distribution.

Ventoy's separate WIM boot helper is not downloaded by default because it is not needed for the selected ISO set and requires separate compatibility review.

Do not add WIM boot helper files until the official Ventoy instructions and the specific image's requirements have been checked.

## Component notes

- SystemRescue is the primary general-purpose Linux rescue environment and officially lists GParted, GNU ddrescue, TestDisk, Memtest, filesystem tools, and network tools.
- Rescuezilla provides graphical imaging and restore workflows and publishes Clonezilla-compatible images.
- Memtest86+ 9.00 is open source, but its Secure Boot certificate is not Microsoft's signing certificate.
- Linux Mint Xfce is included in all capacity profiles; Windows 11 is included in the 16 GB and 64 GB profiles.
- NixOS, Zorin Lite, Fedora Workstation, both Pop!_OS variants, and Kali Live are in the 64 GB profile.
- UBCD 5.3.9 is a legacy BIOS-only diagnostic image in the 8 GB and 64 GB profiles; it does not boot on UEFI-only systems.
- UBCD includes tools under different licenses; review those terms before sharing or redistributing its image.
- Clonezilla is an expert imaging alternative in the 64 GB profile and overlaps with Rescuezilla.
- Super Grub2 Disk is in the Developer profile and requires explicit risk acknowledgement because the selected classic ISO does not support Secure Boot.
- TestDisk and PhotoRec are available as a portable Windows application and an official Linux archive for workflows where a live rescue ISO is not convenient.
- The Linux archive is stored without extraction because exFAT does not preserve Unix executable permissions; use SystemRescue's built-in tools or extract it to a Linux filesystem.
- Kali is included only in the 64 GB profile and must only be used for systems and networks the operator is authorized to assess.
- Hiren's PE is evaluated but excluded from managed downloads because of its revoked bootloader warning and unresolved bundle licensing.
- CPU-Z, GPU-Z, HWiNFO, CrystalDiskInfo, and other proprietary freeware are not bundled by default; use their official download pages and review their license terms.
- Drivers are not bundled as a generic pack; obtain the exact driver from the computer or device manufacturer's official support page.
- Firmware folders contain reference notes only; firmware updates are not automated because a wrong-model flash can make a device unusable.
- Clonezilla is omitted from the Standard profile because it overlaps with Rescuezilla, but is available in the 64 GB profile as an expert alternative.
- GParted Live is omitted because SystemRescue already includes GParted.

See [the research note](docs/research.md) for date-stamped evaluations of MediCat, Hiren's PE, SystemRescue, Super Grub2 Disk, Rescuezilla, Clonezilla, GParted Live, hardware diagnostics, and the operating-system candidates.

The component-by-component selection and licensing rationale is also available in [the tool catalog](docs/tool-catalog.md), and `init` copies it to the USB for offline reference.

## Security and reliability

- Downloads are restricted to manifest-approved HTTPS URLs and HTTPS redirects.
- SHA-256 is mandatory before a component is marked installed.
- Configured detached or cleartext checksum signatures require GnuPG and a pinned signer fingerprint.
- The manager does not execute downloaded tools or ISOs.
- The manager never writes to raw device paths or invokes disk formatting/partitioning commands.
- The manager requires a manually mounted target directory and applies the selected profile's reserve before copying or importing.
- General-purpose operations preserve 8 GB; the 8 GB and 16 GB profiles use the smaller reserves documented in the manifest.
- The default Secure Boot compatibility field is conservative and must be tested on real hardware.
- exFAT is broadly compatible but does not provide journaling or encryption.
- Keep an independent backup of the USB because flash media can fail.

## Troubleshooting

If a download is interrupted, run the same component command again to resume when supported.

If a SHA-256 or signature check fails, do not boot or import the file.

Remove only the corresponding incomplete manager-owned `.part` file if a server repeatedly returns a corrupt response.

If the free-space check fails, remove optional components through a verified update workflow or choose a larger drive.

If an image does not appear in Ventoy, confirm that it is on the first data partition, has a supported extension, and is not hidden by an existing `.ventoyignore`.

If the theme fails on older hardware, use Ventoy's F7 text-mode fallback.

If Secure Boot rejects an image, consult that image's official compatibility notes before changing firmware settings.

## Development and verification

Run unit tests with the Python standard library:

```sh
python3 -m unittest discover -s tests -v
```

Run a syntax check:

```sh
python3 -m compileall -q rescuekit
```

Tests use temporary directories and local fixtures and do not touch physical disks or download large images.

Real BIOS, UEFI, Secure Boot, 4 GB RAM, old GPU, storage-controller, and device-specific tests remain necessary before field deployment.

## Contributions

Use only official upstream sources and record component provenance, license, version, architecture, firmware support, checksum method, size, and limitations.

Never replace a verified hash with a locally calculated hash unless the official source publishes no hash and the component remains explicitly unverified.

Never add automatic formatting, partitioning, raw-device writes, binary execution, or unauthorized assessment workflows.

Update the research note and manifest together when upstream versions or licensing terms change.

See [CONTRIBUTING.md](CONTRIBUTING.md) for catalog and development guidance, and [SECURITY.md](SECURITY.md) for vulnerability reporting.

## Reference links

- [Ventoy official documentation](https://www.ventoy.net/en/doc_start.html)
- [Ventoy Secure Boot notes](https://www.ventoy.net/en/doc_secure.html)
- [Ventoy theme plugin](https://www.ventoy.net/en/plugin_theme.html)
- [Ventoy menu alias plugin](https://www.ventoy.net/en/plugin_menualias.html)
- [Ventoy persistence plugin](https://www.ventoy.net/en/plugin_persistence.html)
- [SystemRescue downloads](https://www.system-rescue.org/Download/)
- [Microsoft Windows 11 downloads](https://www.microsoft.com/en-us/software-download/windows11)
- [Linux Mint downloads](https://linuxmint.com/download.php)
- [Rescuezilla releases](https://github.com/rescuezilla/rescuezilla/releases)
- [Memtest86+](https://memtest.org/)
