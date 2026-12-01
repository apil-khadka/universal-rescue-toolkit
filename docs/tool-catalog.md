# Evaluated Tool Catalog

This catalog records the selection rationale as of 2026-12-01.

The root [`manifest.json`](../manifest.json) is authoritative for downloadable component versions, hashes, destinations, profiles, and compatibility fields.

## Windows recovery

- Windows 11 x64 26H2 is the official consumer installation and WinRE baseline, and its language-specific ISO hash must be copied from [Microsoft's download page](https://www.microsoft.com/en-us/software-download/windows11).
- Microsoft generates expiring download URLs, so the manager imports rather than scrapes the consumer ISO.
- Windows Setup exposes the repair environment and supports repair, restoration, and installation tasks without adding a third-party Windows PE image.
- The ISO does not grant a Windows license or activation.
- Hiren's BootCD PE 1.0.8 is available from its [official download page](https://www.hirensbootcd.org/download/) at 3.06 GB with SHA-256, but the release is dated 2024-03-06.
- Hiren's About page describes it as an enthusiast-maintained PE image and says its apps are free, safe, and legal, but the bundled tool licenses are not individually listed on the download page.
- Hiren's official [USB boot instructions](https://www.hirensbootcd.org/usb-booting/) tell users to ignore a revoked UEFI bootloader warning in newer Rufus releases.
- Hiren's is therefore excluded from managed installation until its bootloader revocation and Secure Boot status are resolved without bypassing firmware security.
- Do not ignore a revoked bootloader warning or disable Secure Boot to force this image to boot.
- Microsoft's Windows ADK 10.1.26100.9457 (September 2026) and its separate WinPE add-on support Windows 11 26H2, according to the [official ADK installation page](https://learn.microsoft.com/en-us/windows-hardware/get-started/adk-install).
- A custom WinPE image can be built with Microsoft's ADK and WinPE add-on on a Windows machine, but this repository does not redistribute ADK binaries or automate a PE build.
- No offline malware-signature bundle is shipped because stale definitions could create false confidence; use a current vendor recovery image when its source and license are trusted.
- BOOTICE, BCD editors, registry repair, malware scanners, and driver packs are not bundled as separate downloads in the default profiles because their licensing, current maintenance, or overlap needs individual review.

## Linux and bootloader recovery

- SystemRescue 13.03 is the primary Linux recovery ISO, and its [official download page](https://www.system-rescue.org/Download/) publishes SHA-256, SHA-512, and a detached GPG signature.
- SystemRescue's official [tool list](https://www.system-rescue.org/System-tools/) includes GParted, GNU ddrescue, TestDisk, Memtest, filesystem utilities, and network tools.
- SystemRescue also lists Midnight Commander, editors, and basic network utilities, so no separate Linux file-manager or editor ISO is needed in the default set.
- SystemRescue's [boot manual](https://www.system-rescue.org/manual/Booting_SystemRescue/) documents classic BIOS boot through Syslinux and UEFI boot through GRUB.
- SystemRescue supports common Windows and Linux filesystems, LVM, software RAID, network filesystems, and offline chroot work, but repair actions must be performed only after verifying the exact target and backup state.
- SystemRescue documents that it may automatically activate LVM and RAID, and its `nomdlvm` boot option disables that behavior for forensic or defective-disk work.
- Super Grub2 Disk 2.06s4 is an optional bootloader-recovery image documented for BIOS and UEFI in its [official release post](https://www.supergrubdisk.org/2024/07/30/super-grub2-disk-2-06s4-downloads/).
- The selected classic CD image is not Secure Boot enabled, while the separate multiarch USB image is Secure Boot enabled but is not yet tested through Ventoy.

## Backup, partitioning, and data recovery

- Rescuezilla 2.6.2 is the default graphical imaging environment, and its [official release](https://github.com/rescuezilla/rescuezilla/releases/tag/2.6.2) publishes an API SHA-256 asset digest and documents Clonezilla-compatible backup images.
- Clonezilla Live 3.3.5-3 is included in the 64 GB profile as an expert alternative to Rescuezilla; its SHA-256 list and detached signature are verified against the pinned DRBL project key.
- GNU ddrescue's [official documentation](https://www.gnu.org/software/ddrescue/) recommends a mapfile so interrupted reads can resume and damaged copies can be combined.
- GParted Live is an actively released standalone partitioning image with [official downloads and signed checksum files](https://gparted.org/download.php).
- GParted Live is not in the default profiles because SystemRescue already includes GParted.
- TestDisk and PhotoRec 7.2 are provided as a Windows x64 ZIP and a Linux x86_64 tar.bz2 archive from [CGSecurity](https://www.cgsecurity.org/wiki/TestDisk_Download).
- The Windows ZIP is extracted for portable Windows/WinPE use, while the Linux archive is kept compressed because exFAT does not preserve Unix executable permissions.
- Their official [SHA-256 list](https://www.cgsecurity.org/testdisk_sha256.txt) also lists 7.3-WIP, which remains a work-in-progress build rather than the selected stable package.

## Hardware diagnostics

- Memtest86+ 9.00 is the standalone memory tester, and its [official page](https://memtest.org/) publishes SHA-256 sums.
- Memtest86+ supports x86 legacy BIOS and UEFI, but its current Secure Boot CA is not Microsoft-signed.
- smartmontools 7.5 is the open-source SMART and storage-diagnostic project listed at [smartmontools.org](https://www.smartmontools.org/).
- CrystalDiskInfo 9.9.5 is available from [CrystalMark](https://crystalmark.info/en/software/crystaldiskinfo/), and its Windows health coverage includes SMART and NVMe information.
- HWiNFO provides Windows hardware inventory and monitoring from its [official download page](https://www.hwinfo.com/).
- CPU-Z 3.02 provides a portable Windows ZIP from [CPUID](https://www.cpuid.com/softwares/cpu-z.html).
- GPU-Z provides a no-install Windows utility from [TechPowerUp](https://www.techpowerup.com/gpuz/), but its terms restrict redistribution in commercial packages.
- CPU-Z, GPU-Z, HWiNFO, and CrystalDiskInfo are not included in the default image set because their freeware redistribution terms differ and current versions are best obtained directly from their publishers.
- Generic driver packs and offline antivirus signatures are omitted because they become stale quickly and can be model-specific or license-restricted.

## Networking and authorized security

- SystemRescue provides the basic offline network tools needed for connectivity checks and file transfer.
- Kali Linux Live 2026.3 is available as an opt-in Developer component with its official [per-image SHA-256](https://www.kali.org/get-kali/).
- Kali is not a general rescue environment, and its assessment tools must be used only on systems and networks the operator is authorized to assess.
- Wireshark 4.6.10 offers current Windows, macOS, and source packages from its [official download page](https://www.wireshark.org/download.html).
- Wireshark is free and open source, and Windows live capture requires Npcap.
- Nmap 7.993 offers official platform packages and detached signatures from [nmap.org](https://nmap.org/download.html), but its custom Nmap Public Source License is not identical to the GNU GPL.
- iperf3 3.22.1 is an actively maintained three-clause BSD throughput tester documented at [software.es.net/iperf](https://software.es.net/iperf/).
- tcpdump 4.99.7 and libpcap 1.11.1 are current stable releases from [tcpdump.org](https://www.tcpdump.org/), and both are BSD-3 licensed.
- These standalone network utilities are kept as official-source references rather than default payloads because recovery media already overlap and packet capture or scanning requires explicit authorization.

## Operating-system images

- Essential, Standard, and Developer remain tool-focused; the capacity profiles include a few OS images for common install needs.
- The Standard profile contains SystemRescue, Memtest86+, Rescuezilla, and portable Windows TestDisk/PhotoRec.
- The Developer profile adds the compressed Linux TestDisk/PhotoRec archive and Super Grub2 Disk.
- The 8 GB profile adds Linux Mint Xfce and legacy UBCD to Standard, the 16 GB profile prioritizes Windows 11 media instead of UBCD, and the 64 GB profile includes both plus additional recovery and installer images.
- Kali Live is included only in the 64 GB profile, requires `--allow-risky`, and must be used only for explicitly authorized security assessment.
- NixOS 26.05 exposes graphical and minimal x86_64 images with adjacent hashes from [nixos.org/download](https://nixos.org/download/).
- The NixOS manual documents BIOS/MBR and UEFI/GPT installation but warns that Secure Boot may need to be disabled to boot its installer.
- Zorin OS 18.1 Lite has an official download and SHA-256 reference, remains supported through at least June 2029, and is planned to sunset after the Zorin 18 series.
- Fedora Workstation 45 is a stable x86_64 image with a signed SHA-256 checksum list and is included in the 64 GB profile.
- Pop!_OS 26.04 LTS offers separate generic and NVIDIA x86_64 images with official SHA-256 values, and both are included as manual imports in the 64 GB profile.
- Pop!_OS requires Secure Boot to be disabled; its generic image supports Intel/AMD graphics and older NVIDIA GPUs, while the NVIDIA image targets NVIDIA 16 Series and newer.
- Ultimate Boot CD 5.3.9 is included in the 8 GB and 64 GB profiles for legacy diagnostics, but it is dated 2020 and supports BIOS/CSM only.
- The 16 GB profile leaves UBCD out to preserve room for the Windows installer and its 512 MB reserve.

## Licensing and update policy

- Each managed download is restricted to a manifest-approved HTTPS URL and must pass the configured SHA-256 check.
- Components with configured official signatures require GnuPG and a pinned signer fingerprint before they are marked installed.
- Ventoy configuration replacements are optional, path-validated, and never authored automatically for a boot image.
- A current hash is not guessed from a local download when the upstream release changes.
- Downloadable proprietary utilities require publisher-specific licensing review before they can be added to a profile.
- Date-sensitive releases and sizes must be checked on the official pages before modifying the manifest.

## Expanded audit: what to install and where to grow

The official [SystemRescue tool catalog](https://www.system-rescue.org/System-tools/) includes GParted, GNU ddrescue, TestDisk, PhotoRec, GSmartControl, hardware inventory tools, memory testing, filesystem repair, LVM tools, SSH, tcpdump, and network utilities.
The [SystemRescue package list](https://www.system-rescue.org/Detailed-packages-list/) confirms that its image also carries packages such as GSmartControl, stress-ng, hwinfo, and nvme-cli.
Keep SystemRescue as the main Linux recovery image rather than adding separate GParted Live, a second Linux file-recovery ISO, or standalone Linux networking images.
Keep Rescuezilla as the straightforward graphical imaging and restore option, and offer Clonezilla as an expert alternative in the largest profile.
Keep Memtest86+ as the standalone memory test because it can run independently of a Linux desktop, with the existing Secure Boot caveat clearly shown.
Keep Windows TestDisk/PhotoRec as a small portable convenience, while treating SystemRescue's copy as the primary offline recovery option.

MediCat's [official homepage](https://medicatusb.com/) still publishes the `v21.12` archive, while its [installer repository](https://github.com/mon5termatt/medicat_installer) continues to receive installer updates.
This means MediCat remains a useful discovery list, but the current installer activity is not evidence that the bundled utilities have current versions.
Hiren's [published PE contents](https://www.hirensbootcd.org/download/) are a useful checklist for Windows-side tools, but the available image is still version 1.0.8 from 2024 and its boot instructions include an unacceptable revoked-bootloader warning.
Do not install either bundled PE image in the Standard profile.

[PhoenixPE](https://github.com/PhoenixPE/PhoenixPE) is the preferred expansion path for a richer Windows PE because it is actively maintained, supports Windows 11 26H2 sources, and lets the builder select the applications.
PhoenixPE requires an x64 Windows build host and a compatible Windows source image, so list it as a locally built optional image rather than as a manager-downloaded component.
Microsoft's [WinPE build instructions](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/download-winpe--windows-pe) provide the official minimal alternative using the Windows ADK and separate WinPE add-on.
The Windows 11 installation ISO remains an optional user-selected OS image and also provides Microsoft's standard setup and recovery environment.

Do not bundle generic driver packs or offline malware signatures because they become stale and can be model-specific or license-restricted.
Use the selected computer manufacturer's driver downloads when an exact device model is known, and add those files manually under `Drivers/` when needed.
SystemRescue already supplies basic offline networking, hardware identification, storage health, partition editing, filesystem tools, and SSH, so extra portable utilities should solve a specific gap before they enter a profile.
Microsoft's [Sysinternals Suite](https://learn.microsoft.com/en-us/sysinternals/downloads/sysinternals-suite) is a useful Windows-side follow-up toolkit, but its [license terms](https://learn.microsoft.com/en-us/sysinternals/license-terms) prohibit publishing the software for others to copy.
Keep Sysinternals and proprietary Windows hardware utilities as official vendor links for users to download, instead of mirroring them in the managed payload.

The Standard profile remains SystemRescue, Memtest86+, Rescuezilla, and portable Windows TestDisk/PhotoRec.
The capacity profiles are 8 GB, 16 GB, and 64 GB total USB capacities, with profile-specific reserves recorded in the manifest.
The 8 GB and 16 GB profiles use 256 MB and 512 MB reserves because preserving 8 GB on those drives is impossible.
The 64 GB profile keeps 8 GB free and has an estimated payload of about 40.37 GB, leaving room for filesystem variation and later additions.
Every install or import still plans against measured free space on the mounted data partition before writing.
Use the Custom profile to include only the OS images and tools needed for a particular drive.
The manifest remains the installable-tool catalog, and the `Operating_Systems/` folders remain simple user-managed ISO destinations when a user prefers to source an installer directly.

MediCat's [official documentation index](https://medicatusb.com/docs/) groups tools into backup/restore, boot repair, diagnostics, live OS, partitioning, and other categories.
Its lists include useful candidates such as Clonezilla, Rescuezilla, Super GRUB2 Disk, MemTest86+, UBCD, SystemRescue, TestDisk, and PhotoRec, alongside commercial tools such as Acronis, EaseUS, and MiniTool.
The toolkit keeps the open-source or clearly licensed options with distinct value, rejects duplicate live images when SystemRescue already provides the function, and does not bundle commercial or unclear-license utilities.
MediCat's [licensing note](https://medicatusb.com/docs/medicat/legal/licensing/) says bundled programs may have separate commercial terms, so its directory remains a discovery list rather than a redistribution source.
