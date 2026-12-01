# Universal Windows and Linux Rescue Toolkit — Research Note (2026-11-30)

This note keeps exactly one sentence per line so that each claim can be reviewed and cited independently.
Scope of this phase is research only, and no code, USB writes, or binary downloads were performed.
All version and size facts below are date-sensitive as of 2026-11-30 and must be rechecked on the official pages at build time.
A claim tagged VERIFIED was read directly from an official first-party page during this research.
A claim tagged ASSUMPTION is a sizing inference that must be measured on the real USB stick before committing to it.
A claim tagged SECONDARY comes from a non-official source and must be confirmed against the official page before use.
No ISO, image, driver, or utility binary was downloaded, executed, or hash-verified during this research.

## 1 — Ventoy core facts (official docs)

VERIFIED: Ventoy is an open-source tool that boots ISO, WIM, IMG, VHDx, and EFI files directly from USB without extraction, and its official site is https://www.ventoy.net with documentation starting at https://www.ventoy.net/en/doc_start.html.
VERIFIED: Ventoy supports x86 Legacy BIOS plus IA32 UEFI, x86_64 UEFI, ARM64 UEFI, and MIPS64EL UEFI according to https://www.ventoy.net/en/index.html.
VERIFIED: Ventoy supports IA32 and x86_64 UEFI Secure Boot with documented notes and caveats at https://www.ventoy.net/en/doc_secure.html.
VERIFIED: Some machines require enabling the Allow Microsoft 3rd Party UEFI CA option in firmware before Ventoy will boot, as documented at https://www.ventoy.net/en/doc_secure.html.
VERIFIED: The Ventoy data partition defaults to exFAT and the project lists FAT32, exFAT, NTFS, UDF, XFS, Btrfs, and Ext2 plus Ext3 plus Ext4 as supported main-partition filesystems at https://www.ventoy.net/en/index.html.
VERIFIED: Ventoy explicitly supports ISO files larger than 4 GB according to https://www.ventoy.net/en/index.html.
VERIFIED: After installation the USB stick carries a small boot partition plus a large first data partition that holds image files and an optional ventoy folder, as described at https://www.ventoy.net/en/doc_disk_layout_gpt.html.
VERIFIED: A fresh Ventoy install formats and therefore wipes the target USB disk, while the update operation is documented as data-nondestructive at https://www.ventoy.net/en/doc_non_destructive.html.
ASSUMPTION: Any third-party repartitioning of the Ventoy stick, for example shrinking exFAT to add a persistence or data partition, risks breaking updates and must be treated as unsupported unless the exact release notes allow it.
VERIFIED: Ventoy offers Windows GUI plus Linux GUI, Linux WebUI, Linux command line, and a LiveCD management path, all indexed at https://www.ventoy.net/en/doc_start.html.
VERIFIED: All Ventoy customization lives in one JSON file at slash ventoy slash ventoy dot json on the data partition, and the GUI configurator VentoyPlugson exists to edit it, per https://www.ventoy.net/en/plugin_entry.html.
VERIFIED: Top-level ventoy dot json keys include control, theme, auto_install, persistence, menu_alias, menu_tip, menu_class, injection, auto_memdisk, image_list and image_blacklist, conf_replace, dud, password, and custom_boot, per the plugin index at https://www.ventoy.net/en/doc_start.html combined with https://www.ventoy.net/en/plugin_imagelist.html and https://www.ventoy.net/en/plugin_control.html.
VERIFIED: The menu alias plugin shows a display alias in the boot menu without renaming the underlying file, per https://www.ventoy.net/en/plugin_menualias.html.
VERIFIED: The menu can switch dynamically between ListView and TreeView directory-tree modes, per https://www.ventoy.net/en/doc_treeview.html.
VERIFIED: Ventoy is based on GRUB2 so standard GRUB2 themes can be applied through the theme plugin at https://www.ventoy.net/en/plugin_theme.html.
VERIFIED: The global control plugin takes a control array of string key-value pairs for global behavior, per https://www.ventoy.net/en/plugin_control.html.
VERIFIED: The image list plugin accepts either image_list or image_blacklist but never both at once, per https://www.ventoy.net/en/plugin_imagelist.html.
VERIFIED: Ventoy's conf_replace plugin supports global and BIOS/UEFI-specific boot-config replacements for ISO9660 images, requires replacement files under 2 MB on the same partition, and does not modify the ISO on disk, per https://www.ventoy.net/en/plugin_bootconf_replace.html.
VERIFIED: Linux persistence is supported through per-image backend image files created by the shipped CreatePersistentImg tooling and referenced from ventoy dot json, per https://www.ventoy.net/en/plugin_persistence.html.
VERIFIED: Exact per-distro persistence labels, filesystem choices, and persistence dot conf requirements must be copied from the persistence table shipped with the chosen Ventoy release at https://www.ventoy.net/en/plugin_persistence.html rather than from memory.
VERIFIED: Ventoy documents a checksum workflow for detecting incompletely flushed USB copies before boot, per https://www.ventoy.net/en/doc_checksum.html.
VERIFIED: The project claims more than 1400 tested image files with a public list at https://www.ventoy.net/en/isolist.html.
VERIFIED: Official Ventoy downloads are distributed through SourceForge with published SHA-256 values, and the project instructs users to verify the hash, per https://www.ventoy.net/en/download.html.
VERIFIED as date-sensitive: The newest release named on the Ventoy homepage during this research is Ventoy 1 dot 1 dot 18 dated 2026-10-09 at https://www.ventoy.net/en/index.html.
SECONDARY flag: Btrfs appears in the homepage filesystem list but third-party install guides report that detailed layout and FAQ pages do not cover it, so Btrfs must not be selected without checking the release documentation.

## 2 — Rescue toolkits (official sources)

VERIFIED: Hiren's BootCD PE x64 version 1 dot 0 dot 8 is the current official download at https://www.hirensbootcd.org/download/ with ISO filename HBCD_PE_x64 dot iso.
VERIFIED: The official Hiren download page lists the ISO size as 3 decimal 06 GB and 3291686912 bytes at https://www.hirensbootcd.org/download/.
VERIFIED: The official Hiren download page publishes ISO MD5, SHA1, and SHA-256 values alongside the file at https://www.hirensbootcd.org/download/.
VERIFIED: The official Hiren content listing for version 1 dot 0 dot 8 includes TestDisk 7 dot 2, PhotoRec 7 dot 2, CrystalDiskInfo 9 dot 2 dot 2, CPU-Z 2 dot 09, GPU-Z 2 dot 57, HWiNFO 7 dot 68 build 5300, GSmartControl 1 dot 1 dot 4, and Lazesoft plus AOMEI plus Macrium plus Acronis imaging tools at https://www.hirensbootcd.org/download/.
VERIFIED: Hiren's own About page says the PE edition is developed by enthusiasts, describes its bundled apps as free, safe, and legal, and its page metadata is dated 2024-01-28 at https://www.hirensbootcd.org/about/.
RISK flag: Hiren's BootCD PE has no release newer than 1 dot 0 dot 8 listed on its official download page, and the latest official release is dated 2024-03-06, so it is not suitable as a default maintained component.
RISK flag: Hiren's bundled utility license texts are not enumerated on the download page, so do not redistribute it outside personal use without separately auditing the bundled licenses and Hiren's current terms.
RISK flag: Hiren's official USB guide tells users to ignore a revoked UEFI bootloader warning in newer Rufus releases, so this project excludes Hiren from managed installation until its Secure Boot chain is resolved without bypassing firmware protections.
VERIFIED: MediCat USB presents itself as a compiled diagnostic and recovery toolkit using Ventoy as its boot engine at https://medicatusb.com/.
VERIFIED: MediCat publishes MD5 and SHA1 hashes for its MediCat dot USB dot v21 dot 12 dot 7z archive directly on its homepage at https://medicatusb.com/.
VERIFIED: MediCat provides Windows and Linux batch plus bash installers and Torrent plus Magnet plus direct-mirror downloads at https://medicatusb.com/.
SECONDARY: MediCat is reported at roughly 21 to 22 GB and to require a 32 GB or larger USB stick, which makes it a poor fit for a deduplicated 64 GB multi-ISO stick unless it becomes the single payload.
RISK flag: MediCat aggregates a large third-party tool collection with per-tool licensing terms, and its v21 dot 12 payload naming suggests possible staleness, so the current release, size, and license terms must be re-verified at https://medicatusb.com/ before adoption.
VERIFIED: SystemRescue is an Arch-based x86_64 live rescue system whose official download page is https://www.system-rescue.org/Download/.
VERIFIED as date-sensitive: SystemRescue 13 dot 03 for amd64 was released on 2026-11-07 at 1368 MiB according to https://www.system-rescue.org/Download/.
VERIFIED: SystemRescue publishes SHA-256, SHA-512, and GnuPG signature files for every ISO at https://www.system-rescue.org/Download/.
VERIFIED: SystemRescue documents copy-to-RAM boot options, checksum boot verification, and YAML-based boot configuration at https://www.system-rescue.org/manual/Booting_SystemRescue/.
VERIFIED: SystemRescue documents classic BIOS boot through Syslinux and UEFI boot through GRUB at the same manual page.
VERIFIED: SystemRescue automatically activates discovered LVM and software RAID by default, and documents the `nomdlvm` boot option to prevent activation when that could cause writes.
VERIFIED: Rescuezilla recommends the 64-bit 2 dot 6 dot 2 resolute ISO based on Ubuntu 26 dot 04 as its current stable download at https://rescuezilla.com/download.
VERIFIED: Rescuezilla requires a 1 GB RAM PC with 2 GB recommended and a USB stick plus an external disk for backup images, per https://rescuezilla.com/download.
VERIFIED: Rescuezilla is released under the GNU GPL according to the footer of https://rescuezilla.com/download.
SECONDARY: Rescuezilla 2 dot 6 dot 2 dates to May 2026 with a Secure Boot fix in the 2 dot 6 series, so Secure Boot behavior on 2026 firmware must be smoke-tested rather than assumed.
VERIFIED: Clonezilla live offers a Debian-based stable branch, currently 3 dot 3 dot 5-3, plus Ubuntu-based alternative stable builds, with CHECKSUMS dot TXT and GPG signature files for each branch at https://clonezilla.org/downloads.php.
VERIFIED: Clonezilla documents that all live versions support legacy BIOS machines at https://clonezilla.org/downloads.php.
ASSUMPTION: Current Clonezilla live ISO size is roughly 400 to 550 MB based on recent release history, and the exact byte count must be taken from the CHECKSUMS file of the chosen branch at build time.
VERIFIED: GParted Live publishes its stable 64-bit ISO, currently gparted-live-1 dot 8 dot 1-6-amd64 dot iso, only for amd64 since the 1 dot 7 dot 0-1 release at https://gparted.org/download.php.
VERIFIED: GParted Live states that its amd64 image works with UEFI Secure Boot at https://gparted.org/download.php.
ASSUMPTION: Current GParted Live ISO size is roughly 500 to 600 MB and must be confirmed from the SourceForge stable directory linked at https://gparted.org/download.php.
VERIFIED: Super Grub2 Disk is a minimal bootloader-rescue image for finding and booting broken GRUB and Windows installations, with documentation and source links at https://www.supergrubdisk.org/super-grub2-disk/.
ASSUMPTION: Super Grub2 Disk ISO size is in the tens of megabytes and must be confirmed on its stable download page before budgeting.

## 3 — Recovery and diagnostic utilities (official sources)

VERIFIED: TestDisk and PhotoRec 7 dot 2 stable from 2024-02-22 is published by CGSecurity under GPL version 2 or later at https://www.cgsecurity.org/wiki/TestDisk.
VERIFIED: CGSecurity publishes portable Windows 64-bit ZIP and Linux x86_64 tar.bz2 builds for TestDisk and PhotoRec 7 dot 2 with SHA-256 values at https://www.cgsecurity.org/wiki/TestDisk_Download and https://www.cgsecurity.org/testdisk_sha256.txt.
VERIFIED: TestDisk runs on DOS, Windows and Windows Server, Linux, FreeBSD plus NetBSD plus OpenBSD, SunOS, and macOS according to https://www.cgsecurity.org/wiki/TestDisk.
VERIFIED: TestDisk rebuilds partition tables and boot sectors while PhotoRec recovers file content, and both ship inside Hiren's BootCD PE and most Linux rescue ISOs, per https://www.cgsecurity.org/wiki/TestDisk and https://www.hirensbootcd.org/download/.
SECONDARY: TestDisk and PhotoRec 7 dot 3 exists only as work-in-progress beta, so the toolkit should standardize on 7 dot 2 unless the beta becomes stable.
VERIFIED: GNU ddrescue is a mapfile-based data-recovery copier that resumes interrupted rescues and merges multiple damaged copies, documented at https://www.gnu.org/software/ddrescue/.
VERIFIED: GNU ddrescue recommends pairing damaged-medium recovery with lzip and lziprecover for long-term archival repair, per https://www.gnu.org/software/ddrescue/.
VERIFIED: Memtest86 Plus is the open-source memory tester whose official home is https://memtest.org/.
VERIFIED as date-sensitive: Memtest86 Plus 9 dot 00 was released 2026-10-15 and is the current official release at https://memtest.org/.
RISK flag: Memtest86 Plus 9 dot 00 is signed but not by Microsoft, so its Secure Boot path requires enrolling its CA certificate or temporarily disabling Secure Boot, as documented at https://memtest.org/.
VERIFIED: smartmontools 7 dot 5 was released on 2025-04-30 and project development moved from SourceForge Subversion to GitHub, per https://www.smartmontools.org/.
VERIFIED: GSmartControl 2 dot 0 dot 2 is the graphical front end for smartctl from smartmontools, per the news entries at https://www.smartmontools.org/.
VERIFIED: CrystalDiskInfo is a Windows HDD plus SSD plus partial USB plus RAID plus NVMe health utility whose official page is https://crystalmark.info/en/software/crystaldiskinfo/.
VERIFIED as date-sensitive: CrystalDiskInfo 9 dot 9 dot 5 is dated 2026-11-15 on the official news line at https://crystalmark.info/en/software/crystaldiskinfo/.
VERIFIED: HWiNFO provides hardware analysis, monitoring, and reporting for Windows and DOS with a free download at https://www.hwinfo.com/.
VERIFIED: CPU-Z for Windows x86 and x64 is freeware that reports CPU, mainboard, memory type plus timings plus SPD, and per-core clocks, with classic version 3 dot 02 plus portable ZIP packaging at https://www.cpuid.com/softwares/cpu-z.html.
VERIFIED: GPU-Z is a free lightweight Windows utility for video-card and GPU information that needs no installation, with an optional installer, at https://www.techpowerup.com/gpuz/.
VERIFIED: GPU-Z may not be redistributed as part of a commercial package and its SDK needs a separate commercial arrangement, per https://www.techpowerup.com/gpuz/.
PRACTICAL NOTE: Portable builds of CPU-Z, GPU-Z, CrystalDiskInfo, and HWiNFO can live as plain files on the Ventoy exFAT data partition instead of as boot entries, which avoids ISO duplication entirely.

## 3.1 — Authorized network diagnostics

VERIFIED as date-sensitive: Wireshark 4 dot 6 dot 10 is the current stable release on its official download page, which offers Windows x64, a PortableApps package, macOS, source, and signed release metadata at https://www.wireshark.org/download.html.
VERIFIED: Wireshark is free and open-source software, and live packet capture on Windows requires Npcap according to https://www.wireshark.org/download.html.
RISK flag: Keep Wireshark current because protocol dissectors and capture-file parsers receive security fixes, and capture only traffic the operator is authorized to inspect.
VERIFIED as date-sensitive: Nmap 7 dot 993 is the current stable release on https://nmap.org/download.html, which publishes platform packages plus detached GPG signatures and SHA-1 release hashes.
VERIFIED: Nmap's source is distributed under its own Nmap Public Source License, which is similar to but not identical to the GNU GPL, per https://nmap.org/npsl/.
RISK flag: Nmap is an active network-scanning tool and remains opt-in; do not run it against systems or networks without explicit authorization.
VERIFIED as date-sensitive: iperf3 3 dot 22 dot 1 was announced on 2026-11-19 and is released under a three-clause BSD license, per https://software.es.net/iperf/.
VERIFIED: iperf3 is officially supported on Ubuntu Linux, FreeBSD, and macOS and performs active throughput measurements that require a test peer, per https://software.es.net/iperf/.
VERIFIED as date-sensitive: tcpdump 4 dot 99 dot 7 and libpcap 1 dot 11 dot 1 are the maintained stable release lines on https://www.tcpdump.org/, and both use a three-clause BSD license.
RISK flag: The tcpdump project marks libpcap 1 dot 10 as unmaintained, so any separately bundled tcpdump build must also use a current libpcap.
RECOMMENDATION: Keep these as official vendor links or user-selected portable downloads rather than default ISO payloads because SystemRescue and Kali already supply overlapping networking capabilities and capture/scan use needs explicit authorization.

## 4 — OS installer images (official sources, architectures, licensing, versions, sizes)

VERIFIED: Microsoft's official consumer Windows 11 ISO source is https://www.microsoft.com/en-us/software-download/windows11 with a separate ARM64 page.
VERIFIED: The Microsoft download is multi-edition x64 installation media and downloading it does not itself license or activate Windows.
VERIFIED as date-sensitive: The Microsoft download page currently identifies Windows 11 2026 Update version 26H2, provides separate x64 and ARM64 downloads, and displays SHA-256 values for each language at https://www.microsoft.com/en-us/software-download/windows11.
VERIFIED: Microsoft's consumer download links are generated after edition and language selection and expire 24 hours after creation, while the page tells users to compare the ISO SHA-256 with its published language-specific value.
VERIFIED as date-sensitive: Microsoft lists Windows ADK 10.1.26100.9457 from September 2026 and a separate WinPE add-on as supporting Windows 11 26H2 at https://learn.microsoft.com/en-us/windows-hardware/get-started/adk-install.
VERIFIED: Linux Mint 22 dot 3 Zena is offered in Cinnamon, MATE, and Xfce editions from the official portal at https://linuxmint.com/download.php.
VERIFIED: Linux Mint 22 dot 3 Xfce is listed at 2 decimal 8 GB and provides `sha256sum.txt` plus `sha256sum.txt.gpg` on its official edition page at https://www.linuxmint.com/edition.php?id=327.
VERIFIED: Linux Mint documents checking the signed checksum list and gives macOS-specific `shasum -a 256` guidance at https://linuxmint-installation-guide.readthedocs.io/en/latest/verify.html.
VERIFIED: Linux Mint documents that its ISO boots in both EFI and BIOS modes at https://linuxmint-installation-guide.readthedocs.io/en/latest/boot.html.
VERIFIED: Fedora Workstation downloads from the official project at https://fedoraproject.org/workstation/download with a matching Xfce spin at the Fedora spins pages.
SUPERSEDED on 2026-12-01: Fedora Workstation 45 is now listed as the stable release on its official page; the earlier beta observation is retained here as historical research.
VERIFIED: Fedora publishes GPG-signed CHECKSUM files and documents verifying the CHECKSUM signature first and then the ISO against it.
SECONDARY: Fedora keeps roughly a 13-month lifecycle, which makes it the worst long-shelf-life choice on this stick and better suited to the Developer profile than to long-term rescue storage.
VERIFIED: Pop OS lives officially at https://system76.com/pop, and System76 describes it as free to download, use, and modify.
UNVERIFIED: The fetched System76 page did not expose a current NVIDIA ISO version, stable channel, size, or checksum, so do not add Pop OS to an automatically downloadable profile until its official download metadata is confirmed.
VERIFIED: Zorin OS 18 dot 1 downloads are split into paid Pro plus free Core plus free Education at https://zorin.com/os/download/.
VERIFIED: Zorin OS Lite remains available and supported in the 17 and 18 series until at least June 2029 and is planned for sunset from Zorin OS 19 onward, per https://help.zorin.com/docs/getting-started/getting-zorin-os-lite/.
VERIFIED: Zorin OS 18 dot 1 Lite has a direct official download link, an official SHA-256 reference, and support through at least June 2029 at https://help.zorin.com/docs/getting-started/getting-zorin-os-lite/.
VERIFIED: NixOS 26 dot 05 is the current official release and exposes graphical plus minimal x86_64 ISO downloads with adjacent SHA-256 files at https://nixos.org/download/.
VERIFIED: The NixOS manual documents installation on both BIOS/MBR and UEFI/GPT systems and warns that Secure Boot may need to be disabled at https://nixos.org/manual/nixos/stable/index.html.
ASSUMPTION: NixOS graphical and minimal ISO byte sizes must be read from the official channel endpoints at download time rather than guessed from third-party listings.
VERIFIED: Kali Linux installer, virtual-machine, ARM, mobile, cloud, and container images all originate from https://www.kali.org/get-kali/.
VERIFIED as date-sensitive: The official Kali page currently advertises the 2026 dot 3 point release and publishes SHA-256 values beside its x86_64 installer images at https://www.kali.org/get-kali/.
RISK flag: Kali is a security-testing distribution, not a general rescue environment, so keep it opt-in and use its security tools only on systems and networks the operator is authorized to assess.
SUPERSEDED on 2026-12-01: System76 now publishes current Pop!_OS 26.04 LTS generic and NVIDIA x86_64 image hashes on its official download page.
RISK flag: Only performance and licensing facts above that cite an official page are safe to repeat in user-facing docs, and every SECONDARY size or date must be re-verified before it constrains the storage budget.

## 5 — Checksum and signature practices (official)

VERIFIED: Ventoy publishes SHA-256 for its release archives and tells users to check the hash, per https://www.ventoy.net/en/download.html.
VERIFIED: SystemRescue publishes SHA-256 plus SHA-512 plus GnuPG detached signatures per ISO at https://www.system-rescue.org/Download/.
VERIFIED: Hiren's BootCD PE publishes MD5 plus SHA1 plus SHA-256 for its ISO on the same official page as the download at https://www.hirensbootcd.org/download/.
VERIFIED: Fedora requires a two-step check of the GPG-signed CHECKSUM file and then the ISO through its documented sha256sum workflow.
VERIFIED: Mint publishes a GPG-signed checksum list, Kali publishes per-image SHA-256 values, and Clonezilla publishes signed CHECKSUMS files, so each must be verified using the project-documented method at download time.
RULE: Every ISO on the stick must be checksum-verified before first boot, the expected and actual hashes must be recorded in the build log, and any mismatch fails that image.

## 6 — Recommended low-duplication shortlist

SystemRescue is the recommended general-purpose Linux rescue system because its official tool list includes GParted, ddrescue, TestDisk, Memtest, filesystem utilities, and network tools.
Rescuezilla is the recommended graphical disk-imaging environment, while Clonezilla remains an optional expert alternative rather than a duplicate default.
The Microsoft Windows 11 x64 ISO is the official Windows setup and recovery baseline, but it must be imported from Microsoft's expiring official link and checked against the official language-specific SHA-256 value.
Hiren's BootCD PE is excluded from managed installation because its official USB guide says to ignore a revoked UEFI bootloader warning, despite the image's useful Windows PE utilities.
VERIFIED: Super Grub2 Disk 2 dot 06s4 was published 2024-07-30 with a SHA-256 list and BIOS plus UEFI images at https://www.supergrubdisk.org/2024/07/30/super-grub2-disk-2-06s4-downloads/.
RISK flag: The classic multiarch CD ISO is documented as not Secure Boot enabled, while the separate multiarch USB image is Secure Boot enabled but is not verified here with Ventoy.
Memtest86 Plus 9 dot 00 is the recommended standalone memory tester, with the explicit caveat that its CA is not Microsoft-signed.
Do not bundle CPU-Z, GPU-Z, HWiNFO, or other proprietary freeware without confirming each license and redistribution permission; offer official vendor links instead.
GParted Live is excluded from Standard because SystemRescue already includes GParted, and Clonezilla is optional because Rescuezilla covers the ordinary GUI backup and restore workflow.
MediCat is excluded from the default profiles because its official page currently promotes a v21 dot 12 archive and its payload duplicates multiple recovery environments.
Kali stays opt-in for authorized security assessment, and NixOS graphical plus Zorin Lite are optional operating-system installers rather than core recovery tools.
SUPERSEDED on 2026-12-01: System76 now publishes verifiable Pop!_OS 26.04 LTS generic and NVIDIA x86_64 images; see the capacity-tier findings below.

## 7 — Preliminary storage budgets for nominal 64 GB media (ASSUMPTION — measure the actual volume)

ASSUMPTION: A nominal 64 GB USB may expose roughly 62.43 GB on its data partition, but actual capacity must be measured before each install or update.
ASSUMPTION: Essential comprises SystemRescue at 1 decimal 43 GB and Memtest86 Plus at a combined 0 decimal 13 GB download/extraction ceiling, totaling about 1 decimal 57 GB before filesystem overhead.
ASSUMPTION: Standard adds Rescuezilla at 1 decimal 72 GB and the compressed plus extracted Windows TestDisk/PhotoRec package at 0 decimal 2 GB, totaling about 3 decimal 49 GB before filesystem overhead.
ASSUMPTION: Developer adds the compressed Linux TestDisk/PhotoRec archive and optional Super Grub2 Disk to Standard, totaling about 3 decimal 69 GB before filesystem overhead; Super Grub2 is not Secure Boot compatible.
SUPERSEDED on 2026-12-01: The planner uses actual free bytes plus manifest size ceilings and applies the reserve configured for the selected capacity profile.
RISK flag: Windows 11, Kali, NixOS, Zorin, and Pop OS download sizes can change, so each profile must be re-budgeted from the current official metadata before copying.
RISK flag: A 4 GB RAM target computer favors lightweight live images such as SystemRescue and Mint Xfce, but memory suitability and Secure Boot support must be smoke-tested on representative hardware rather than inferred from ISO compatibility.
RISK flag: Secure Boot behavior must be smoke-tested per ISO because Ventoy Secure Boot support does not guarantee that every third-party ISO shim will enroll cleanly.

## 8 — Source list (official first-party pages read in this phase)

https://www.ventoy.net/en/index.html
https://www.ventoy.net/en/doc_start.html
https://www.ventoy.net/en/download.html
https://www.ventoy.net/en/doc_secure.html
https://www.ventoy.net/en/doc_disk_layout_gpt.html
https://www.ventoy.net/en/doc_non_destructive.html
https://www.ventoy.net/en/plugin_entry.html
https://www.ventoy.net/en/plugin_control.html
https://www.ventoy.net/en/plugin_imagelist.html
https://www.ventoy.net/en/plugin_bootconf_replace.html
https://www.ventoy.net/en/plugin_menualias.html
https://www.ventoy.net/en/plugin_theme.html
https://www.gnu.org/software/grub/manual/grub/html_node/Theme-file-format.html
https://www.ventoy.net/en/plugin_persistence.html
https://www.ventoy.net/en/doc_treeview.html
https://www.ventoy.net/en/doc_checksum.html
https://www.ventoy.net/en/isolist.html
https://www.hirensbootcd.org/download/
https://www.hirensbootcd.org/about/
https://www.hirensbootcd.org/usb-booting/
https://medicatusb.com/
https://www.system-rescue.org/Download/
https://www.system-rescue.org/releases/13.03/systemrescue-13.03-amd64.iso.sha256
https://www.system-rescue.org/manual/Booting_SystemRescue/
https://rescuezilla.com/download
https://github.com/rescuezilla/rescuezilla/releases/tag/2.6.2
https://clonezilla.org/downloads.php
https://gparted.org/download.php
https://www.supergrubdisk.org/super-grub2-disk/
https://www.supergrubdisk.org/2024/07/30/super-grub2-disk-2-06s4-downloads/
https://www.cgsecurity.org/wiki/TestDisk
https://www.cgsecurity.org/wiki/TestDisk_Download
https://www.cgsecurity.org/testdisk_sha256.txt
https://www.gnu.org/software/ddrescue/
https://memtest.org/
https://memtest.org/download/v9.00/sha256sum.txt
https://www.smartmontools.org/
https://crystalmark.info/en/software/crystaldiskinfo/
https://www.hwinfo.com/
https://www.cpuid.com/softwares/cpu-z.html
https://www.techpowerup.com/gpuz/
https://www.wireshark.org/download.html
https://nmap.org/download.html
https://nmap.org/npsl/
https://software.es.net/iperf/
https://www.tcpdump.org/
https://www.microsoft.com/en-us/software-download/windows11
https://learn.microsoft.com/en-us/windows-hardware/get-started/adk-install
https://linuxmint.com/download.php
https://www.linuxmint.com/edition.php?id=327
https://linuxmint-installation-guide.readthedocs.io/en/latest/verify.html
https://linuxmint-installation-guide.readthedocs.io/en/latest/boot.html
https://fedoraproject.org/workstation/download
https://fedoraproject.org/spins/xfce/download
https://system76.com/pop
https://zorin.com/os/download/
https://help.zorin.com/docs/getting-started/getting-zorin-os-lite/
https://help.zorin.com/docs/getting-started/check-the-integrity-of-your-copy-of-zorin-os/
https://nixos.org/download/
https://nixos.org/manual/nixos/stable/index.html
https://nixos.org/manual/nixos/stable/index.html
https://channels.nixos.org/nixos-26.05/latest-nixos-graphical-x86_64-linux.iso.sha256
https://www.kali.org/get-kali/

## 9 — Additional Windows recovery platforms and bundled-tool audit (2026-12-01)

VERIFIED: MediCat's current official homepage still identifies its payload archive as `MediCat.USB.v21.12.7z` and publishes MD5 and SHA-1 values, but does not publish a SHA-256 value there; https://medicatusb.com/.
VERIFIED: MediCat's installer repository is actively maintained separately from the v21.12 payload, and its current README says the installer can install or update Ventoy, optionally format a drive, extract MediCat, and verify files; https://github.com/mon5termatt/medicat_installer.
VERIFIED: MediCat's installer README asks for approximately 30 GiB or more of free space and supports Windows and Linux installers; it does not list macOS as a supported installer host; https://github.com/mon5termatt/medicat_installer.
INFERENCE: An actively updated installer does not establish that the bundled MediCat applications are current, so treat the v21.12 collection as a source of candidate tool ideas rather than as the project's managed payload.
VERIFIED: The Hiren's BootCD PE page lists useful Windows PE tools including GSmartControl, CrystalDiskInfo, TestDisk, PhotoRec, DiskGenius, imaging tools, VeraCrypt, Sysinternals Suite, and network utilities, but the published ISO is version 1.0.8 dated 2024-03-06; https://www.hirensbootcd.org/download/.
RISK flag: Hiren's current bundled application versions include several old releases and the project still instructs users to ignore a revoked UEFI bootloader warning, so do not promote the full image to a default profile; https://www.hirensbootcd.org/download/ and https://www.hirensbootcd.org/usb-booting/.
RECOMMENDATION: Re-evaluate individual Hiren and MediCat applications one at a time against each publisher's current official download, hash or signature, license, update mechanism, and recovery value instead of copying the entire bundle.
VERIFIED: PhoenixPE is an actively developed MIT-licensed project for building a customizable Windows 10 or 11 WinPE recovery environment, and its 2026-10-25 release adds Windows 11 26H2 source support; https://github.com/PhoenixPE/PhoenixPE/releases and https://github.com/PhoenixPE/PhoenixPE/blob/master/LICENSE.
VERIFIED: PhoenixPE's project code is MIT-licensed, while its license explicitly leaves third-party tools under their own terms; https://github.com/PhoenixPE/PhoenixPE/blob/master/LICENSE.
VERIFIED: PhoenixPE's build process requires a Windows x64 host and a compatible Windows source image, and the project warns that app choices may require extra files or configuration; https://github.com/PhoenixPE/PhoenixPE/wiki/Building-PhoenixPE.
RECOMMENDATION: PhoenixPE is the strongest maintained route found for a richer Windows PE, but document it as an optional locally built image because the toolkit is managed from macOS and cannot safely redistribute the included third-party applications as one bundle.
VERIFIED: Microsoft's official WinPE workflow requires both the Windows ADK and the separate WinPE add-on, then creates bootable USB, ISO, or VHD media; https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/download-winpe--windows-pe.
RECOMMENDATION: Keep Microsoft's WinPE build as the clean baseline for Windows boot and deployment repair, and use PhoenixPE only when a Windows x64 build host and individually reviewed application licenses are available.
VERIFIED: The Microsoft Sysinternals Suite download is 192.2 MB and includes utilities such as Autoruns, Process Explorer, Process Monitor, RAMMap, TCPView, Sigcheck, and PsTools; https://learn.microsoft.com/en-us/sysinternals/downloads/sysinternals-suite.
RISK flag: Sysinternals' license permits installing and using copies on devices but prohibits publishing the software for others to copy, so the toolkit must link to Microsoft's download page rather than mirror or redistribute the suite; https://learn.microsoft.com/en-us/sysinternals/license-terms.
RECOMMENDATION: Add a short offline Windows PE build guide and a curated vendor-download reference for selected Windows utilities, but do not copy proprietary freeware into the default profile without an explicit redistribution grant.

## 10 — Capacity-targeted tiers and expanded MediCat audit (2026-12-01)

DECISION: The 8 GB, 16 GB, and 64 GB labels refer to nominal total USB capacities, not payload targets.
DECISION: Keep Standard as the compact recovery-tool profile and add three capacity profiles with their own size budgets and free-space reserves.
DECISION: The 8 GB profile uses a 256 MB reserve, the 16 GB profile uses a 512 MB reserve, and the 64 GB profile keeps the original 8 GB reserve.
VERIFIED PLAN: The 8 GB profile estimates 7,493,804,224 bytes for Standard recovery tools, Linux Mint Xfce, and UBCD, leaving 506,195,776 bytes free on an exact 8 GB volume before the 256 MB reserve.
VERIFIED PLAN: The 16 GB profile estimates 15,190,804,224 bytes for Standard recovery tools, Linux Mint Xfce, and Windows 11 x64 manual import, leaving 809,195,776 bytes free on an exact 16 GB volume before the 512 MB reserve.
VERIFIED PLAN: The 64 GB profile estimates 40,373,804,224 bytes and includes the 16 GB contents, Clonezilla, UBCD, Linux TestDisk/PhotoRec, Fedora, Pop!_OS generic and NVIDIA images, NixOS, Zorin Lite, and Kali.
RISK flag: A marketed 16 GB USB may expose less than the nominal capacity after the Ventoy EFI partition and filesystem overhead, so the measured plan is authoritative and may refuse the complete tier.
RISK flag: UBCD 5.3.9 is a BIOS/CSM-only image dated 2020 and is included in the 8 GB and 64 GB tiers for legacy diagnostics; its embedded utilities have mixed licenses.
DECISION: The 16 GB profile omits UBCD because adding it to the Windows installer set would violate the 512 MB reserve.
RISK flag: The 64 GB profile includes Kali and therefore requires the explicit `--allow-risky` acknowledgement.
RECOMMENDATION: Use the Custom profile when the user does not want every optional operating-system installer in the 64 GB set.

VERIFIED: MediCat's [official documentation index](https://medicatusb.com/docs/) groups its catalog into areas including backup/restore, boot repair, diagnostics, live OS, and partition management.
VERIFIED: The documentation points to candidates including Rescuezilla, Clonezilla, Super Grub2 Disk, MemTest86+, UBCD, SystemRescue, TestDisk, and PhotoRec, as well as commercial tools such as Acronis, EaseUS, and MiniTool.
VERIFIED: MediCat's [licensing notice](https://medicatusb.com/docs/medicat/legal/licensing/) says software in the bundle may be subject to different commercial terms and leaves license responsibility with the user.
RECOMMENDATION: Use MediCat's site to discover categories and potential tools, then review each publisher source, hash/signature, license, maintenance status, and functional overlap before adding it to a profile.

VERIFIED: Clonezilla Live stable 3.3.5-3 is listed on the [official download page](https://www.clonezilla.org/downloads.php), and its AMD64 ISO SHA-256 is published in the [official checksum list](https://www.clonezilla.org/downloads/stable/checksums.php).
VERIFIED: Clonezilla signs its checksum list with the DRBL project key fingerprint `54C0821A48715DAFD61BFCAF667857D045599AFD`; AMD64 builds support Secure Boot according to the official download notes.
RECOMMENDATION: Keep Clonezilla as an expert alternative in the 64 GB profile because Rescuezilla is easier for ordinary graphical cloning workflows.
VERIFIED: Ultimate Boot CD 5.3.9 is 803 MB, publishes SHA-256 `054c6d41cfe169de8ca93a084612793ecdacb401fb827b174d155966289f6f1b`, and explicitly does not support UEFI boot according to its [official download page](https://www.ultimatebootcd.com/download.html).
RISK flag: UBCD is dated 2020, so keep it for old BIOS machines only and do not rely on it as the modern hardware diagnostic environment.

VERIFIED: Fedora Workstation 45 was released on 2026-11-03 and the [official page](https://fedoraproject.org/workstation/download/) lists the x86_64 live ISO at 2.7 GiB with SHA-256 `68338c6bfe4f0d64151f2e47efe9f44a8855ad05b460e56b844fb3fa2c9a3beb`.
VERIFIED: Fedora documents verifying the ISO against a signed CHECKSUM file, and its [security page](https://fedoraproject.org/ga/security/) publishes the Fedora 45 signing-key fingerprint `4F50A6114CD5C6976A7F1179655A4B02F577861E`.
IMPLEMENTED: The manifest pins Fedora's signed cleartext CHECKSUM file and its Fedora 45 signing key, and the importer verifies that signature before accepting the ISO.
VERIFIED: System76's [official download page](https://system76.com/download-pop/) lists Pop!_OS 26.04 LTS generic x86_64 at 2.87 GB with SHA-256 `3588f8339cd8f7ffa7e96dc00ddea8084f0145508a040d7f96f5f5acdf59dd97`.
VERIFIED: System76 lists its Pop!_OS 26.04 LTS NVIDIA x86_64 image at 3.51 GB with SHA-256 `ebbaf2d323c8fe49298d326840630ae58f4b52fe2b4d89fc6a94620b6c9f2171` and requires Secure Boot to be disabled for either image.
IMPLEMENTED: The two Pop!_OS images are configured as official-page manual imports with pinned SHA-256 values because the download page generates its file links dynamically.

IMPLEMENTED: Capacity-specific reserves now apply to profile plans, profile installs, direct downloads, updates, and manual imports when the matching `--profile` option is provided.
IMPLEMENTED: The manifest schema describes profile target capacity and reserve as byte counts, and the CLI reads profile choices from the manifest.
IMPLEMENTED: Manual imports now verify configured checksum signatures, including Fedora's cleartext-signed checksum format, before publishing an image.
