# Offline Rescue Quick Reference

This guide is a short field checklist, not a substitute for the device manufacturer's service manual.

## Before you begin

- Confirm that you are authorized to service the computer and any data on it.
- Ask the owner what must be preserved and whether any disk is encrypted.
- If Windows uses BitLocker, locate the recovery key before changing firmware settings or boot files.
- Disconnect unrelated external disks so they cannot be selected by mistake.
- If the storage device may be failing, stop unnecessary reads and image it to a different healthy disk before repair attempts.
- Photograph error messages and record firmware mode, disk layout, and changes you make.
- Never run `clean`, `format`, repartition, initialize, or destructive write operations unless the owner has explicitly approved the exact target and has a verified backup.

## Choose a boot environment

The 8 GB, 16 GB, and 64 GB labels refer to nominal USB capacities; use the live storage plan because the Ventoy data partition may be smaller than the label.

The 8 GB profile includes UBCD for legacy BIOS diagnostics, while the 16 GB profile prioritizes Windows installation media; the 64 GB profile includes both.

- Use the computer's one-time boot menu, commonly opened with F12, F11, Esc, or a vendor-specific key.
- Prefer UEFI boot for UEFI-installed operating systems and legacy boot only when the machine or OS requires it.
- Ventoy may require firmware enrollment for Secure Boot, and some images may still need Secure Boot disabled.
- Press F7 in Ventoy to switch to its text menu if the graphical menu is unreadable.
- Use SystemRescue for Linux recovery, filesystem inspection, partition tools, and read-only data access.
- Before forensic or damaged-disk work involving LVM or software RAID, use SystemRescue's documented `nomdlvm` boot option to prevent automatic volume activation.
- Use Rescuezilla for guided disk imaging and restore operations.
- Use Memtest86+ for standalone memory diagnostics.
- Use the Microsoft Windows installer to enter Windows Recovery Environment or launch Windows Setup.
- Use UBCD only on BIOS/CSM systems because it does not support UEFI boot.
- Use Kali only for network or security work that is explicitly authorized.

## Protect data first

- Record disks and partitions before changing anything, and verify device model, capacity, and filesystem.
- Mount damaged or unknown filesystems read-only for initial inspection when the recovery environment supports it.
- Do not run filesystem repair on a mounted filesystem.
- Do not write recovered files back to the source disk.
- For a failing disk, use a resumable imaging workflow and retain its mapfile on healthy storage.
- Test the backup image by opening or verifying it before attempting a restore.
- Do not format a drive just because it appears as RAW, unallocated, or unreadable.

## Windows recovery

- From Windows Setup, choose **Repair your computer** rather than **Install now** when the goal is repair.
- Try Startup Repair before manual boot configuration changes.
- Use System Restore or uninstall a recent update when the failure began immediately after that change.
- Back up the registry hive or create a disk image before manual registry edits.
- Do not run boot-record or BCD repair commands copied from an unknown source.
- Do not bypass BitLocker, licensing, account controls, or organizational security policy.
- Treat a malware scan as a triage step because offline scanners may have outdated definitions.

## Linux recovery

- Begin with read-only inspection of disks, partitions, filesystems, LVM volumes, and RAID state.
- Check logs and boot configuration before reinstalling kernels or changing GRUB.
- Unlock encrypted volumes only with the owner's authorization and correct credentials.
- Back up configuration and boot files before editing them.
- Mount the installed system's filesystems carefully before entering a chroot.
- Run filesystem repair only on an unmounted filesystem and only after preserving a backup or image.
- Use the distribution's own package manager and repositories when network access is safe and available.

## Hardware and storage checks

- Run Memtest86+ for at least one complete pass; repeat testing if an intermittent memory fault is suspected.
- Treat any memory error as a hardware fault until proven otherwise.
- Read SMART and NVMe health information before running long benchmarks on a questionable drive.
- Stop stress tests if temperatures, fan behavior, smell, noise, or power symptoms become abnormal.
- A healthy SMART summary does not prove that a disk has no faults.
- Compare a suspected failing drive with a known-good cable, port, and power source where practical.

## Networking and security

- Prefer basic connectivity, DNS, route, and throughput checks before packet capture.
- Capture traffic only with permission from the network owner and users whose traffic may be present.
- Run Nmap or other assessment tools only against systems and networks for which you have explicit authorization.
- Do not attempt credential attacks, exploitation, persistence, or evasion as part of ordinary troubleshooting.
- Keep recovered systems isolated from production networks until malware and integrity concerns are resolved.

## Stop and escalate when

- The target disk identity is uncertain.
- The only copy of important data is on a failing device.
- Encryption keys or authorization are unavailable.
- A proposed operation would overwrite partitions, boot records, registry hives, or user data.
- The system shows signs of electrical damage, liquid exposure, overheating, or repeated disk disconnects.
- Secure Boot, storage controller mode, RAID metadata, or firmware behavior is not understood.

## After the repair

- Record what was changed and what remains unverified.
- Reconnect external disks only after confirming the machine boots safely.
- Re-enable Secure Boot or other firmware protections if they were temporarily changed and the system supports them.
- Verify that the repaired system starts, networking works, and important files are accessible.
- Keep the original image, logs, and recovery notes until the owner confirms the outcome.
