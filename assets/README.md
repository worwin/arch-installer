# Desktop Assets

## Qtile

`qtile/config.py` preserves the repository owner's reference X11 configuration:
Alt modifier, Alacritty, F12 terminal shortcut, nine groups, Columns/Max layouts
and a bottom bar. The existing MIT notice is retained in the file.

The wallpaper path now points to a system-wide asset instead of a file in one
user's Pictures directory. Placeholder bar labels have been removed.

A guarded, runtime-only compatibility alias covers the X11 UnmapWindow API
mismatch observed with Qtile 0.37.1 and python-xcffib 1.11.0. It delegates to
UnmapWindow with is_checked=False only when UnmapWindowUnchecked is absent.
It does not edit installed libraries or override an upstream implementation.
Review/remove it when the packaged Qtile/library combination no longer needs it.

## Wallpaper

`wallpapers/arch_black_and_white_simple.png` was supplied by the repository
owner, who confirmed authorship and authorized its inclusion in this public
installer. No broader third-party reuse license has been specified.

The Arch Linux name and logo remain subject to the Arch Linux trademark policy.
This personal installer is not an official Arch Linux project.

The original wallpaper is included without image modifications. Its SHA256 is:

```text
4dad40f48b9369eacd333cdd2e7de8e3c3f2fd3c02c103f88f99fce60229b0bb
```

## Optional Hyprland And Login Assets

`hypr/` contains the separate Hyprland 0.57 Lua profile and a Hyprpaper 0.8
configuration. `waybar/` contains its own bar files, separate from other user
Waybar configurations. These are not applied by the default Qtile installer.

`lightdm/50-arch-installer.conf` is an optional GTK greeter drop-in enabling a
session selector, clock and power menu. It does not replace the display manager.

Configuration API references:
[Hyprland 0.57 example](https://github.com/hyprwm/Hyprland/blob/v0.57.2/example/hyprland.lua),
[Hyprpaper](https://github.com/hyprwm/hyprpaper/tree/v0.8.5).
