-- Optional Hyprland 0.57 profile. Qtile remains the default Hyper-V session.
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })

hl.config({
    general = {
        gaps_in = 4,
        gaps_out = 8,
        border_size = 2,
        layout = "dwindle",
    },
    input = { kb_layout = "us", follow_mouse = 1 },
    decoration = {
        rounding = 4,
        blur = { enabled = false },
        shadow = { enabled = false },
    },
    animations = { enabled = false },
    misc = { disable_hyprland_logo = true, force_default_wallpaper = 0 },
})

hl.on("hyprland.start", function()
    hl.exec_cmd("/usr/lib/hyprpolkitagent/hyprpolkitagent")
    hl.exec_cmd("swaybg -i /usr/share/backgrounds/arch-installer/arch_black_and_white_simple.png -m fill")
    hl.exec_cmd("waybar -c ~/.config/waybar/arch-installer/config.json -s ~/.config/waybar/arch-installer/style.css")
    -- Laptop power management is opt-in; VMs do not sleep by default.
    hl.exec_cmd("if [ -f ~/.config/hypr/arch-installer-hypridle.conf ]; then exec hypridle -c ~/.config/hypr/arch-installer-hypridle.conf; fi")
end)

hl.bind("ALT + Return", hl.dsp.exec_cmd("alacritty"))
hl.bind("F12", hl.dsp.exec_cmd("alacritty"))
hl.bind("ALT + W", hl.dsp.window.close())
hl.bind("ALT + T", hl.dsp.window.float({ action = "toggle" }))
hl.bind("ALT + CTRL + Q", hl.dsp.exec_cmd("hyprctl dispatch 'hl.dsp.exit()'"))

hl.bind("ALT + H", hl.dsp.focus({ direction = "left" }))
hl.bind("ALT + L", hl.dsp.focus({ direction = "right" }))
hl.bind("ALT + K", hl.dsp.focus({ direction = "up" }))
hl.bind("ALT + J", hl.dsp.focus({ direction = "down" }))

for i = 1, 9 do
    hl.bind("ALT + " .. i, hl.dsp.focus({ workspace = i }))
    hl.bind("ALT + SHIFT + " .. i, hl.dsp.window.move({ workspace = i }))
end

hl.bind("ALT + mouse:272", hl.dsp.window.drag(), { mouse = true })
hl.bind("ALT + mouse:273", hl.dsp.window.resize(), { mouse = true })
