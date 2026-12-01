# Architecture and implementation plan

## Decisions

The project will use a small Python command-line manager built on the standard library so it can run on macOS, Linux, and Windows without a dependency installation step.

JSON will be the canonical component manifest format because the standard library can parse and validate it, and Ventoy itself consumes JSON.

The manifest will describe each component's version, official source, checksum/signature method, size ceiling, license, architecture, firmware compatibility, destination, update method, dependencies, and limitations.

Installed version, verified digest, and installation path will be recorded with the component entry so the manifest remains the source of truth for both the catalog and the local USB inventory.

The manager will never install Ventoy, format a disk, repartition a device, mount a volume, execute a downloaded program, or choose a target disk automatically.

Ventoy installation will remain an explicit manual prerequisite because the official first-time install erases the selected disk, while Ventoy's documented update operation is nondestructive.

The Ventoy data partition will remain exFAT, with category folders under `/UniversalRescue/` and Ventoy's required plugin configuration under `/ventoy/ventoy.json` at the data-partition root.

The catalog keeps the Essential, Standard, and Developer tool presets and adds nominal 8 GB, 16 GB, and 64 GB USB capacity profiles.

Capacity profiles use manifest-defined reserves of 256 MB, 512 MB, and 8 GB respectively, because an 8 GB reserve cannot fit on the two smaller drive sizes.

The planner always checks measured free bytes on the mounted data volume, including temporary download space, before writing.

Downloads will be staged, resumed when the server supports HTTP range requests, checked against trusted SHA-256 metadata, and atomically published only after verification.

Where an official signature is available and configured, signature verification will use an installed GnuPG executable and a pinned signer fingerprint; if the signature cannot be validated, the component will not be marked installed.

Microsoft's Windows 11 consumer ISO will use a manual official-download-and-import flow because Microsoft generates expiring links after language selection and publishes language-specific hashes.

No system will be described as Secure Boot compatible solely because Ventoy can boot it; component-specific caveats will be recorded in the manifest and user documentation.

## USB data layout

The first Ventoy partition will contain `/UniversalRescue/` for images, portable files, checksums, documentation, drivers, and firmware references.

The same partition root will contain `/ventoy/ventoy.json` and a small first-party GRUB theme because Ventoy requires this path for its supported plugin configuration.

The `init` command will only create or update files below a user-supplied data-partition directory.

The directory tree will include Operating Systems, Windows Recovery, Linux Recovery, Backup and Recovery, Partition Tools, Hardware Diagnostics, Network and Security, PortableApps, Drivers, Firmware, Documentation, Checksums, and Logs.

## Management workflow

`init` creates the directory tree, copies the selected profile manifest, writes the offline quick-reference guide, and generates the supported Ventoy configuration.

`scan` performs read-only USB and filesystem discovery using platform-native inventory commands and reports mounted paths without selecting a device for writing.

`plan` and `profile` calculate required bytes, temporary download requirements, available bytes, and the remaining-space reserve before any transfer starts.

`download` and `update` fetch only manifest-approved HTTPS sources, resume partial transfers when supported, verify size and SHA-256, verify configured signatures, and publish verified files atomically.

`inventory` reports catalog versions, installed versions, hashes, sizes, source URLs, and verification outcomes without executing component files.

`config` regenerates `/ventoy/ventoy.json` with supported aliases, tree-view organization, an optional image-search root, strict Secure Boot policy, explicit Windows bypass disablement, validated boot-configuration replacement entries, and optional persistence entries only for explicitly configured compatible images.

## Incremental implementation plan

1. Create and validate the manifest schema, component catalog, Essential, Standard, Developer, Custom, and capacity profiles.

2. Implement storage planning and read-only platform-specific USB discovery.

3. Implement safe initialization, Ventoy detection, JSON configuration generation, and the local menu theme.

4. Implement resumable verified downloads, optional pinned-fingerprint signature checks, import of manually downloaded official images, and atomic updates.

5. Implement inventory generation, logs, profile workflows, and removal of superseded files only after successful verification and metadata update.

6. Add standard-library tests, CLI examples, operating-system notes, troubleshooting, licensing provenance, and an offline recovery quick reference.

## Validation boundaries

Unit and integration tests will use temporary directories and local test fixtures; they will not write to physical disks or fetch large images.

No ISO will be downloaded during implementation, and no downloaded binary will be executed.

The test suite uses temporary directories and local fixtures; it does not format physical disks or download large images.

Actual Ventoy boot testing remains pending; BIOS, UEFI, Secure Boot, and hardware compatibility are unverified until tested on target machines.

Official release sizes and checksums are date-sensitive and must be refreshed or revalidated by the manager before an update is installed.

## Source notes

The research note at [research.md](research.md) records the official-source review and flags uncertain release metadata.

Ventoy's official documentation confirms that its configuration belongs at `/ventoy/ventoy.json`, supports the documented theme, alias, and persistence plugins, and distinguishes destructive initial installation from nondestructive upgrades.

SystemRescue's official tool list confirms that the ISO already includes GParted, GNU ddrescue, TestDisk, Memtest, filesystem utilities, and network tools.

Microsoft's official Windows 11 page provides the current version, language-specific SHA-256 values, and time-limited ISO download links, so the implementation will not scrape or synthesize download URLs.
