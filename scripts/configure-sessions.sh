#!/usr/bin/env bash
set -euo pipefail

if [[ "${1:-}" != --apply || $# != 1 ]]; then
  echo 'No changes made. Use sudo bash scripts/configure-sessions.sh --apply.'
  exit 0
fi
(( EUID == 0 )) || { echo 'Run with sudo.' >&2; exit 1; }
SOURCE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
for command in /usr/bin/qtile /usr/bin/start-hyprland /usr/bin/lightdm-gtk-greeter; do
  test -x "${command}"
done
DIRECTORY=/usr/local/share/arch-installer/sessions
CONFIG=/etc/lightdm/lightdm.conf.d/60-desktop-sessions.conf
for path in /usr/local/share/arch-installer "${DIRECTORY}" /etc/lightdm/lightdm.conf.d "${CONFIG}"; do
  [[ ! -L "${path}" ]] || { echo "Refusing symlink: ${path}" >&2; exit 1; }
done
if [[ -d "${DIRECTORY}" ]] && find "${DIRECTORY}" -mindepth 1 -maxdepth 1 \
  ! -name qtile.desktop ! -name hyprland.desktop -print -quit | grep -q .; then
  echo 'Unexpected entries in the managed session directory; review before changing it.' >&2
  exit 1
fi
umask 077
install -d -m 0700 /var/lib/arch-installer/backups
BACKUP="$(mktemp -d /var/lib/arch-installer/backups/session-menu-XXXXXX)"
for path in "${CONFIG}" "${DIRECTORY}/qtile.desktop" "${DIRECTORY}/hyprland.desktop"; do
  [[ ! -e "${path}" ]] || cp --parents -a -- "${path}" "${BACKUP}/"
done
install -d -m 0755 "${DIRECTORY}" /etc/lightdm/lightdm.conf.d
install -m 0644 "${SOURCE}/assets/sessions/qtile.desktop" "${DIRECTORY}/qtile.desktop"
install -m 0644 "${SOURCE}/assets/sessions/hyprland.desktop" "${DIRECTORY}/hyprland.desktop"
install -m 0644 "${SOURCE}/assets/lightdm/60-desktop-sessions.conf" "${CONFIG}"
echo "Two login choices configured. Previous managed files saved in ${BACKUP}."
echo 'Qtile remains the fallback/default. LightDM was not restarted.'
echo "To undo the menu filter, remove ${CONFIG} and restart LightDM only after saving work."
