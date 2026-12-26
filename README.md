# Arch Installer

Small, experimental installer configuration for a personal Arch Linux workstation.
Archinstall remains the installation engine; this repository contains only the
launcher, install-time settings and validation tests. No ISO images, personal
inventories, credentials or development notes belong here.

The installer is available directly on the default branch. It is not yet
validated by an end-to-end Hyper-V installation. Do not use on a disk with data
you need to keep.

The companion documentation workspace is
[worwin/arch-dotfiles](https://github.com/worwin/arch-dotfiles).

## First VM Test

Target: official `archlinux-2026.12.01-x86_64.iso`, Archinstall **4.5**,
Generation 2 Hyper-V, UEFI, Secure Boot disabled, working virtual Ethernet and
a disposable virtual disk of at least 24 GiB. Suggest 4 GiB RAM and 32 GiB disk
for the first test. The launcher refuses non-Hyper-V machines for now.

After connecting the ISO to the network, run as root:

```bash
pacman -Sy --needed git
git clone https://github.com/worwin/arch-installer.git /root/arch-installer
cd /root/arch-installer
bash install.sh --dry-run
```

The package refresh above is for the disposable live ISO only. It is not the
normal update procedure for an installed Arch system. The launcher does not
update Archinstall, fetch scripts, or install dependencies behind your back.
If the Git package install fails, stop and inspect the error rather than
upgrading the entire live environment automatically.

`--dry-run` collects your choices, checks that upstream understands them, then
opens Archinstall in its no-install mode. Exit after reviewing/saving the
configuration. **A dry run does not partition or install**, but upstream may
write logs/configuration files on the live ISO. Do not select any option to save
credentials. Do not upload the entire log directory.

For the actual disposable-VM test, run:

```bash
bash install.sh
```

The launcher lists eligible disks without selecting a default. Enter a disk
number, hostname, administrator username, account password and LUKS passphrase.
For installation, type `ERASE /dev/<selected-disk>` exactly when asked.
Passwords are entered privately, not as shell arguments.

Archinstall then opens with the configuration loaded. Review it and select
**Install** only when ready; its own final confirmation still applies. Never
change the target disk within Archinstall after approving a different disk in
the launcher: cancel and restart instead. The launcher does not use `--silent`
and does not automatically reboot. An exit code of zero can also mean you exited
the menu, so check Archinstall's success message before rebooting.

## Installed Baseline

- Whole selected disk only; no dual boot, resizing or existing-partition reuse.
- GPT, 1 GiB unencrypted EFI at `/boot`, encrypted Btrfs for the remaining space.
- `@`, `@home`, `@swap`; ZRAM enabled. `@swap` is reserved: no physical swapfile
  or hibernation setup in this first iteration.
- GRUB, Qtile on Xorg, LightDM GTK greeter, NetworkManager, PipeWire.
- One sudo administrator; root password login remains disabled.
- US keyboard, English locale, Europe/Berlin timezone as editable defaults.
- Timeshift, grub-btrfs and cron installed; Timeshift-aware grub-btrfs daemon
  configured. **Timeshift initialization, snapshot scheduling and restore
  validation are not complete yet.** These packages alone are not a backup.
- Hyper-V integration daemons enabled. No AUR, Flatpak app or npm app installs.
- Reference Qtile configuration and the owner's static Arch wallpaper are applied
  automatically. Alt is the main modifier; Alt+Enter or F12 opens Alacritty.
  Existing user Qtile configurations are preserved, not overwritten.

The wallpaper is installed at
`/usr/share/backgrounds/arch-installer/arch_black_and_white_simple.png` and Qtile
uses it in fill mode. The configuration is seeded into both `/etc/skel` and the
accounts Archinstall has already created, without assuming a username. Assets
are bundled in the local install configuration: no second network download or
manual copy is required. See [asset provenance](assets/README.md).

This remains a Qtile/X11 installation. Hyprland and any login-manager changes
are separate future work; the captured configuration does not add either.

## Live Desktop Iteration

You do not need to reinstall to test desktop changes. On an already installed
Arch machine with Qtile, clone this repository as your normal user. From that
clone, run:

```bash
git pull --ff-only
python3 scripts/apply-desktop.py --apply --reload
```

This command validates the profile using the installed Qtile version, backs up
the existing user config, installs the wallpaper with a sudo prompt, and applies
the same profile used by fresh installations. It reloads Qtile, not LightDM, so
it does not intentionally close your applications or log you out. No flags means
no changes. Do not run this script as root or run the disk installer on an
already installed system.

Backups and a receipt with the repository commit and asset checksums are stored
in `~/.local/state/arch-installer/backups/qtile-*/`. To restore a previous config,
copy that backup's `config.py.before` over `~/.config/qtile/config.py` and reload
Qtile. Backups remain on the machine and are not uploaded to GitHub.

The live helper also checks for crashed/import-error widgets after a reload and
reports those failures rather than treating an accepted reload request as proof
that the bar works. The profile includes a conditional, runtime-only X11 API
compatibility fallback; see [asset notes](assets/README.md).

Qtile always shows workspaces 1 and 2, shows other workspaces only when occupied
or currently viewed, underlines the active workspace, uses 4-pixel
window margins and labels its cancellable session exit button `Log Out`.
Alt+Tab still switches Columns/Max layouts even though the layout label is hidden.
The 28-pixel bottom bar uses larger workspace numbers, a centred window title
(clamped when space is limited) and extra clock spacing. All windows have
the same two-pixel dark grey border, with no focus-outline highlighting.
X11 sessions start Picom with the XRender backend, 12-pixel rounded corners,
94% active/90% inactive opacity and no blur or fading. The logout countdown
is four seconds, with a fixed-width button to keep its cancel label visible.
Picom uses full redraw (`--no-use-damage`): a Hyper-V focus-switch test showed
missing border edges with incremental redraw. Full redraw kept all four edges
visible in captured tests, but may cost more CPU. Rounded corners still clip
the square Qtile border; this is not native curved-border rendering.
Qtile Wayland gets the same bar and
gaps but not rounded corners: this Qtile version has no native rounding option,
and Picom cannot composite Wayland windows.

Qtile is the baseline for Hyper-V. Hyprland is an optional laptop/lab
profile, subject to GPU compatibility; more RAM alone does not establish that
a virtual GPU can run a Wayland compositor. Only tested choices should become
installer defaults.

## Optional Hyprland Profile

Hyprland 0.57.x can be installed alongside Qtile for laptop/lab testing. It is
not part of the default disk installer yet. Its separate package list is
`packages/hyprland.txt`; install that set with a normal complete Arch upgrade,
then run as your desktop user:

```bash
python3 scripts/prepare-hyprland.py --apply
```

This verifies the Lua config with the installed Hyprland binary and prepares
Hyprland and a separate Waybar profile, keeping backups and a receipt.
The wallpaper uses swaybg: Hyprpaper 0.8.5 exited with a missing-protocols
error in our Hyper-V session, while swaybg successfully created the background.
It does not launch a compositor, replace Qtile, enable a display manager, change
Hyper-V memory settings or prove GPU compatibility. The existing shared wallpaper
must be installed first using the Qtile desktop profile.

The initial profile uses Alt+Enter/F12 for Alacritty, Alt+W to close a window,
Alt+T for floating, Alt+1 through Alt+9 for workspaces, and Alt+Ctrl+Q to log out.
Animations, blur and shadows are initially disabled for a conservative baseline.
Hyprpolkitagent starts with the session to provide graphical administrator prompts.
Laptop power timers are opt-in: install `packages/hyprland-power.txt`, then use
`python3 scripts/prepare-hyprland.py --apply --power-management` on an installed
Hyprland machine. After 15 idle minutes the screen turns off (input wakes it
without locking); after 60 total idle minutes it locks and suspends to RAM.
On resume it requires the existing login password through Hyprlock/PAM. No
password is stored. Media/presentation idle inhibitors are respected. This does
not configure hibernation, change lid-close policy or enable sleep on the default
Hyper-V installation. Suspending interrupts remote access and background jobs.
The helper only writes backed-up configuration: first screen-off/wake and
suspend/resume tests must be performed on the actual laptop. Keep SSH available
and have physical access when first testing the lock screen.
The wallpaper and bottom bar clock match the Qtile profile.

`assets/lightdm/50-arch-installer.conf` is an optional GTK greeter drop-in for
`/etc/lightdm/lightdm-gtk-greeter.conf.d/50-arch-installer.conf`. It exposes the
session, clock and power menus without replacing LightDM or changing the default
Qtile session. Back up any existing same-named file before installing it; do not
restart LightDM during an active desktop session.

On the next login, select **Hyprland**, not the UWSM entry, for the initial test.
If the session fails, return to **Qtile**. A successful config check is not a
successful compositor/graphics test. A Hyper-V basic framebuffer may not support
Hyprland's rendering requirements, even when software OpenGL is available.

The separate EFI `/boot` is not part of root snapshots. Kernel-update recovery
must be tested before describing snapshots as a reliable rollback mechanism.
Booting a snapshot and permanently restoring it are different operations.

## Safety And Credentials

The launcher excludes read-only, removable, mounted, active-swap and open mapped
disks, and rechecks the selected disk before handing control to Archinstall.
This is not a substitute for backups or reading the final erase confirmation.

Our temporary configuration and credentials are private files under the live
ISO's RAM-backed `/run`, removed when our launcher exits normally or handles an
interruption. The account password is hashed before it reaches that file; LUKS
requires the plaintext passphrase during installation. A forced power-off or
`SIGKILL` cannot run cleanup; rebooting the live ISO clears its RAM-backed files.
Archinstall has its own logging/saving behavior: never publish credentials,
password hashes, raw logs or saved configuration without inspection.

## Development Checks

```bash
python3 -m unittest discover -s tests -v
bash -n install.sh
bash -n scripts/configure-target.sh
bash -n scripts/install-desktop.sh
python3 installer.py --preview
```

`--preview` prints only repository defaults, without disk discovery, credentials,
network checks or Archinstall execution. CI also checks the generated schema
against upstream Archinstall in an Arch container using a fake disk object;
this never performs filesystem operations. It does not replace a real VM test.

Still to verify in Hyper-V: dry-run acceptance, explicit cancellation, two-disk
selection safety, encrypted reboot, login, terminal launch, network, sound and
ZRAM. Snapshot/restore testing follows a successful first boot.

References: [Archinstall](https://github.com/archlinux/archinstall/tree/4.5),
[ISO package manifest](https://mirror.23m.com/archlinux/iso/2026.12.01/arch/pkglist.x86_64.txt),
[Hyper-V](https://wiki.archlinux.org/title/Hyper-V).
