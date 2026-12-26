#!/usr/bin/env bash
set -euo pipefail
umask 077

if (( EUID != 0 )) || [[ $# != 2 ]]; then
  echo 'Usage: sudo bash scripts/backup-desktop.sh USER LABEL' >&2
  exit 1
fi
USER_NAME="$1"
LABEL="$2"
[[ "${USER_NAME}" =~ ^[a-z_][a-z0-9_-]*$ && "${LABEL}" =~ ^[a-zA-Z0-9_-]{1,40}$ ]] || exit 1
HOME_DIR="$(getent passwd "${USER_NAME}" | cut -d: -f6)"
[[ "${HOME_DIR}" == /home/* && -d "${HOME_DIR}" && ! -L "${HOME_DIR}" ]] || exit 1
[[ "$(findmnt -no FSTYPE -T /)" == btrfs ]] || { echo 'Btrfs root required.' >&2; exit 1; }
mountpoint -q /boot || { echo 'Expected a separate mounted /boot.' >&2; exit 1; }
for command in timeshift btrfs grub-mkconfig tar sha256sum flock; do
  command -v "${command}" >/dev/null
done
if swapon --show=TYPE --noheadings | grep -Fxq file; then
  echo 'An active swapfile needs review before taking a Btrfs snapshot. No swap was changed.' >&2
  exit 1
fi
exec 9>/run/lock/arch-installer-desktop-backup.lock
flock -n 9 || { echo 'Another desktop backup is running.' >&2; exit 1; }

for path in /var/lib/arch-installer /var/lib/arch-installer/backups; do
  [[ ! -L "${path}" ]] || exit 1
  install -d -m 0700 "${path}"
  [[ "$(stat -c %u "${path}")" == 0 ]] || exit 1
done
STAMP="$(date +%Y%m%d-%H%M%S)"
DEST="$(mktemp -d "/var/lib/arch-installer/backups/${LABEL}-${STAMP}-XXXXXX")"
COMMENT="${LABEL}-${STAMP}"
echo "Recovery files: ${DEST}"

# Root snapshots do not contain the separate EFI partition or @home settings.
tar --one-file-system -C /boot -cpf "${DEST}/boot.tar" .
CONFIGS=()
for path in etc/lightdm etc/timeshift etc/default/grub etc/default/grub-btrfs etc/mkinitcpio.conf etc/fstab; do
  [[ ! -e "/${path}" ]] || CONFIGS+=("${path}")
done
tar -C / -cpf "${DEST}/system-config.tar" "${CONFIGS[@]}"
CONFIGS=()
for path in .config/qtile .config/hypr .config/waybar .config/alacritty; do
  [[ ! -e "${HOME_DIR}/${path}" && ! -L "${HOME_DIR}/${path}" ]] || CONFIGS+=("${path}")
done
tar -C "${HOME_DIR}" -cpf "${DEST}/desktop-config.tar" --files-from /dev/null "${CONFIGS[@]}"
pacman -Q > "${DEST}/packages.txt"
pacman -Qqe > "${DEST}/explicit-packages.txt"
findmnt > "${DEST}/mounts.txt"
for archive in "${DEST}"/*.tar; do
  tar -tf "${archive}" >/dev/null
done
(cd "${DEST}" && sha256sum ./*.tar > SHA256SUMS && sha256sum -c SHA256SUMS)

timeshift --btrfs --create --comments "${COMMENT}" --tags O | tee "${DEST}/snapshot-create.txt"
timeshift --btrfs --list | tee "${DEST}/snapshot-list.txt"
grep -Fq -- "${COMMENT}" "${DEST}/snapshot-list.txt"
btrfs subvolume list / > "${DEST}/subvolumes.txt"
grub-mkconfig -o /boot/grub/grub.cfg > "${DEST}/grub-refresh.txt" 2>&1
grep -F -- "${COMMENT}" /boot/grub/grub-btrfs.cfg > "${DEST}/grub-snapshot-entry.txt"
printf '%s\n' "snapshot_comment=${COMMENT}" "desktop_user=${USER_NAME}" \
  'restore_tested=no' 'off_device_backup=no' > "${DEST}/receipt.txt"
echo "Snapshot and archive checks passed: ${DEST}"
echo 'This is a same-disk recovery point, not an off-device backup or a tested restore.'
