#!/usr/bin/env bash
set -euo pipefail

# The optional root is for isolated deployment tests, not a running VM target.
ROOT="${1:-/}"
[[ "${ROOT}" == /* ]] || { echo 'Desktop target root must be absolute.' >&2; exit 1; }
ROOT="${ROOT%/}"
SOURCE="${ROOT}/usr/share/arch-installer/qtile/config.py"
test -r "${SOURCE}"

copy_config() {
  local home="$1" uid="$2" gid="$3"
  local directory="${home}/.config/qtile"

  # Never follow a user's configuration symlink or replace their existing file.
  if [[ -L "${home}" || -L "${home}/.config" || -L "${directory}" ]]; then
    echo "Preserving symlinked configuration: ${home}"
    return
  fi
  if [[ -e "${directory}/config.py" || -L "${directory}/config.py" ]]; then
    echo "Preserving existing Qtile configuration: ${home}"
    return
  fi
  if [[ ! -d "${home}/.config" ]]; then
    install -d -m 0755 -o "${uid}" -g "${gid}" "${home}/.config"
  fi
  if [[ ! -d "${directory}" ]]; then
    install -d -m 0755 -o "${uid}" -g "${gid}" "${directory}"
  fi
  install -m 0644 -o "${uid}" -g "${gid}" "${SOURCE}" "${directory}/config.py"
}

copy_config "${ROOT}/etc/skel" 0 0

# Archinstall creates its accounts before running custom commands. Seed those
# accounts as well as /etc/skel, using numeric ownership rather than a fixed name.
while IFS=: read -r _user _password uid gid _gecos home shell; do
  [[ "${uid}" =~ ^[0-9]+$ && "${gid}" =~ ^[0-9]+$ ]] || continue
  (( uid >= 1000 && uid < 65534 )) || continue
  [[ "${home}" == /home/* && "${home}" != *'/../'* && "${home}" != */.. ]] || continue
  [[ "${shell}" != */nologin && "${shell}" != */false ]] || continue
  [[ -d "${ROOT}${home}" ]] || continue
  copy_config "${ROOT}${home}" "${uid}" "${gid}"
done < "${ROOT}/etc/passwd"
