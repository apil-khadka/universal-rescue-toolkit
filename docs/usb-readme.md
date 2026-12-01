# Universal Rescue Toolkit

This is the boot-media data area for a Ventoy-based rescue drive.

The `Operating_Systems`, recovery, portable-app, diagnostics, network, firmware, and documentation folders contain the selected components and field notes.

The Ventoy menu configuration is stored separately at `/ventoy/ventoy.json` in the data-partition root because that is Ventoy's documented plugin path.

Use `Documentation/QUICK_REFERENCE.md` when working offline.

Use `manifest.json` as the component catalog and installed-version inventory.

The `Checksums` directory contains verification receipts for managed downloads and imports.

This drive is formatted exFAT for broad read/write compatibility, but exFAT does not provide journaling or encryption.

Do not use this toolkit to bypass authorization, licensing, encryption, or security controls.

The manager does not install Ventoy, format disks, repartition devices, or execute downloaded programs.

See this README and the repository documentation for setup, profile, and update instructions.
