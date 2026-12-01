# Contributing

Contributions that improve recovery coverage, compatibility, verification, or documentation are welcome.

## Before changing the catalog

- Prefer actively maintained, reputable projects with free and open-source licenses.
- Use official publisher pages and downloads; do not add binaries to this repository.
- Record the current version, SHA-256 source, detached signature where available, license, architecture, firmware compatibility, size ceiling, update method, and known limitations in `manifest.json`.
- Review every new utility for duplication with SystemRescue, Rescuezilla, Memtest86+, and other existing components.
- Do not add commercial software or tools with unclear redistribution rights to a profile.
- Update the profile component lists, component profile tags, schema if needed, `docs/tool-catalog.md`, and `docs/research.md` together.
- Check that each capacity profile still fits its target and reserve using `python3 -m rescuekit plan --profile <profile>`.
- Keep compatibility claims conservative; test boot behavior on representative BIOS, UEFI, and Secure Boot hardware before describing it as verified.

## Development checks

The manager uses Python's standard library and supports Python 3.10 or newer.

Run the test suite with:

```sh
python3 -m unittest discover -s tests -v
```

Run a syntax check with:

```sh
python3 -m compileall -q rescuekit
```

Tests use temporary directories and local fixtures; they must not format physical disks or download large images.

## License and provenance

Project code and documentation are licensed under Apache License 2.0.

Downloaded operating systems and utilities retain their publishers' licenses and must be reviewed independently.
