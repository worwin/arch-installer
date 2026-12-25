#!/usr/bin/env bash
set -euo pipefail

# Archinstall runs this in the new system's chroot, not on the live ISO.
test -f /etc/arch-release
test -d /etc/lightdm
bash /usr/share/arch-installer/install-desktop.sh
install -d /etc/lightdm/lightdm.conf.d
printf '%s\n' '[Seat:*]' 'greeter-session=lightdm-gtk-greeter' 'user-session=qtile' \
  > /etc/lightdm/lightdm.conf.d/50-arch-installer.conf

install -d /etc/systemd/system/grub-btrfsd.service.d
printf '%s\n' '[Service]' 'ExecStart=' \
  'ExecStart=/usr/bin/grub-btrfsd --syslog --timeshift-auto' \
  > /etc/systemd/system/grub-btrfsd.service.d/50-timeshift.conf
systemctl enable grub-btrfsd.service hv_kvp_daemon.service hv_vss_daemon.service

install -d /etc/arch-installer
printf '%s\n' 'profile=hyperv-qtile' 'recovery_verified=no' \
  > /etc/arch-installer/profile

# Do not activate swap, take snapshots or change the live host from a chroot.
# Timeshift initialization and a real restore test follow the first boot test.
