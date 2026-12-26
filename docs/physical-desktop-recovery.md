# Physical Desktop Recovery

Before changing the laptop's graphics/login packages, review the existing
configuration and recovery tools. Do not copy the VM's Qtile profile over a
physical machine's working settings.

For the currently supported Btrfs-root, separate-boot layout:

```bash
sudo bash scripts/backup-desktop.sh "$USER" pre-hyprland
```

This explicitly requests a Timeshift Btrfs snapshot, archives the separate
`/boot`, the relevant system configuration and the selected user's desktop
settings, records package versions, verifies archive checksums and refreshes
the GRUB snapshot menu. It does not update packages, restart the login manager,
disable swap or reboot. An active swapfile requires review before proceeding.

Recovery data is root-private under `/var/lib/arch-installer/backups/`. Never
upload these archives: configuration files can contain private information.
The helper is optional and is not run inside the disk installer's chroot.

The snapshot covers root, not the separate home subvolume or EFI partition.
Desktop settings and boot files are captured separately for that reason.
Restoring only root after a kernel upgrade can leave `/boot` and the kernel
modules inconsistent. A recovery procedure must match the boot files to the
restored root; a GRUB menu entry alone is not proof of a successful restore.

These are same-disk recovery points. They do not protect against disk loss,
and the script does not claim that a real restore or snapshot boot was tested.

## Two Login Choices

Once Hyprland and Qtile are installed, the optional helper can expose exactly
two local sessions without deleting or editing package-owned desktop files:

```bash
sudo bash scripts/configure-sessions.sh --apply
```

It uses a dedicated session directory and a LightDM configuration drop-in.
Qtile X11 remains the default/fallback until Hyprland has been tested. There
is no automatic logout or LightDM restart. To undo the filter, remove
`/etc/lightdm/lightdm.conf.d/60-desktop-sessions.conf`; restart LightDM only
after saving work. Package-supplied session entries then become visible again.
