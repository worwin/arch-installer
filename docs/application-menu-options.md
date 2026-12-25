# Application Menu Options

Research only: no menu or additional panel has been installed.

## Traditional Menu: Whisker

[Whisker Menu](https://docs.xfce.org/panel-plugins/xfce4-whiskermenu-plugin/start)
offers application categories, search, recent applications and favourites.
Applications can be added to favourites through a right-click menu and reordered
by dragging. This is the closest match here to the requested Start11 workflow.

Whisker is an Xfce panel plugin, not a standalone Qtile widget. A Qtile X11
experiment would need an Xfce panel component, deliberate placement and care to
avoid duplicating the current bar/tray. Installing a whole Xfce desktop is not
necessary just to evaluate a panel, but dependencies and startup integration
must be reviewed first. Do not assume the same integration works on Hyprland.

## Lightweight Launcher: Rofi

[Rofi](https://github.com/davatorium/rofi) provides a searchable application
launcher through its desktop-entry mode and can be bound to a key or bar button.
It is a simpler addition to the current panel, but it is not an equivalent to
a traditional category menu with mouse-managed pinned favourites.

## Recommendation

Keep the current Qtile bar while testing appearance. If the traditional menu
remains the preference, test Whisker as an optional Qtile X11 feature first,
without installing another full desktop or replacing the login manager.

## Terminal Appearance

Both profiles currently launch Alacritty. Terminal colours and the shell prompt
are separate customisations from the desktop and panel window title.
[Starship](https://starship.rs/) is one possible colourful shell prompt;
it is not a terminal emulator and has not been installed or configured here.
