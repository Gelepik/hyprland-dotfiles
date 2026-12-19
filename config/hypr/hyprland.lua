-------------------------------------------------------------------
-- HYPRLAND CONFIG (Lua)
-------------------------------------------------------------------

---------------- MONITORS ----------------
hl.monitor({ output = "eDP-1",    mode = "1920x1080@120", position = "0x0",    scale = 1 }) -- ноут, слева
hl.monitor({ output = "HDMI-A-1", mode = "1920x1080@144", position = "1920x0", scale = 1 }) -- второй, справа

---------------- MY PROGRAMS ----------------
local mainMod  = "SUPER"
local terminal = "kitty"
local menu     = "wofi --show drun"

---------------- AUTOSTART ----------------
hl.on("hyprland.start", function()
    hl.exec_cmd("waybar")
    hl.exec_cmd("dunst")
    hl.exec_cmd("hypridle")
    hl.exec_cmd("swww-daemon")
    hl.exec_cmd("sleep 1 && waypaper --restore")
    hl.exec_cmd("sleep 3 && $HOME/.config/hypr/scripts/waybar-colors.py --apply")
    hl.exec_cmd("sh ~/.config/hypr/scripts/text_animation/anitext.sh")
    hl.exec_cmd("sh ~/.config/hypr/scripts/weather/weather.sh")
    hl.exec_cmd("sh ~/.config/hypr/scripts/autostart-apps.sh")
end)

---------------- ENV ----------------
hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")
hl.env("QT_QPA_PLATFORMTHEME", "qt6ct")
hl.env("GTK_THEME", "Adwaita:dark")

---------------- LOOK AND FEEL ----------------
hl.config({
    general = {
        gaps_in = 5,
        gaps_out = 4,
        border_size = 2,
        col = {
            active_border = { colors = { "rgba(33ccffee)", "rgba(00ff99ee)" }, angle = 45 },
            inactive_border = "rgba(595959aa)",
        },
        resize_on_border = false,
        allow_tearing = false,
        layout = "dwindle",
    },

    decoration = {
        rounding = 10,
        rounding_power = 2,
        active_opacity = 1.0,
        inactive_opacity = 1.0,
        shadow = {
            enabled = true,
            range = 4,
            render_power = 3,
            color = 0xee1a1a1a,
        },
        blur = {
            enabled = true,
            size = 3,
            passes = 1,
            vibrancy = 0.1696,
        },
    },

    animations = { enabled = true },

    master = { new_status = "master" },

    misc = {
        force_default_wallpaper = -1,
        disable_splash_rendering = true,
        disable_hyprland_logo = false,
    },

    input = {
        kb_layout = "us,ru",
        kb_options = "grp:alt_shift_toggle",
        follow_mouse = 1,
        sensitivity = 0,
        numlock_by_default = true,
        touchpad = { natural_scroll = false },
    },
})
hl.config({
    input = {
        accel_profile = "flat",
    },
})
---------------- ANIMATIONS ----------------
hl.curve("easeOutQuint",   { type = "bezier", points = { { 0.23, 1 },    { 0.32, 1 } } })
hl.curve("easeInOutCubic", { type = "bezier", points = { { 0.65, 0.05 }, { 0.36, 1 } } })
hl.curve("linear",         { type = "bezier", points = { { 0, 0 },       { 1, 1 } } })
hl.curve("almostLinear",   { type = "bezier", points = { { 0.5, 0.5 },   { 0.75, 1.0 } } })
hl.curve("quick",          { type = "bezier", points = { { 0.15, 0 },    { 0.1, 1 } } })

hl.animation({ leaf = "global",        enabled = true, speed = 10,   bezier = "default" })
hl.animation({ leaf = "border",        enabled = true, speed = 5.39, bezier = "easeOutQuint" })
hl.animation({ leaf = "windows",       enabled = true, speed = 4.79, bezier = "easeOutQuint" })
hl.animation({ leaf = "windowsIn",     enabled = true, speed = 4.1,  bezier = "easeOutQuint", style = "popin 87%" })
hl.animation({ leaf = "windowsOut",    enabled = true, speed = 1.49, bezier = "linear",       style = "popin 87%" })
hl.animation({ leaf = "fadeIn",        enabled = true, speed = 1.73, bezier = "almostLinear" })
hl.animation({ leaf = "fadeOut",       enabled = true, speed = 1.46, bezier = "almostLinear" })
hl.animation({ leaf = "fade",          enabled = true, speed = 3.03, bezier = "quick" })
hl.animation({ leaf = "layers",        enabled = true, speed = 3.81, bezier = "easeOutQuint" })
hl.animation({ leaf = "layersIn",      enabled = true, speed = 4,    bezier = "easeOutQuint", style = "fade" })
hl.animation({ leaf = "layersOut",     enabled = true, speed = 1.5,  bezier = "linear",       style = "fade" })
hl.animation({ leaf = "fadeLayersIn",  enabled = true, speed = 1.79, bezier = "almostLinear" })
hl.animation({ leaf = "fadeLayersOut", enabled = true, speed = 1.39, bezier = "almostLinear" })
hl.animation({ leaf = "workspaces",    enabled = true, speed = 1.94, bezier = "almostLinear", style = "fade" })
hl.animation({ leaf = "workspacesIn",  enabled = true, speed = 1.21, bezier = "almostLinear", style = "fade" })
hl.animation({ leaf = "workspacesOut", enabled = true, speed = 1.94, bezier = "almostLinear", style = "fade" })

---------------- KEYBINDINGS ----------------
-- Формат для скрипта keybinds.sh:
--   "-- [Категория]" задаёт категорию для всех binds ниже,
--   комментарий в конце строки бинда становится его описанием.
-- Ключ пиши как mainMod .. " + X", чтобы скрипт показал "Win + X".

-- [Приложения]
hl.bind(mainMod .. " + Return", hl.dsp.exec_cmd(terminal))                              -- Терминал (kitty)
hl.bind(mainMod .. " + E",      hl.dsp.exec_cmd("kitty -e yazi"))                       -- Файловый менеджер (yazi)
hl.bind(mainMod .. " + R",      hl.dsp.exec_cmd(menu))                                  -- Меню приложений (wofi)
hl.bind(mainMod .. " + B",      hl.dsp.exec_cmd("/opt/zen-browser-bin/zen-bin"))        -- Браузер Zen
hl.bind(mainMod .. " + T",      hl.dsp.exec_cmd("Telegram"))                            -- Telegram
hl.bind(mainMod .. " + W",      hl.dsp.exec_cmd("waypaper"))                            -- Выбор обоев (waypaper)
hl.bind(mainMod .. " + P",      hl.dsp.exec_cmd('grim -g "$(slurp)" - | wl-copy'))      -- Скриншот области в буфер

-- [Окна]
hl.bind(mainMod .. " + C", hl.dsp.window.close())                                       -- Закрыть окно
hl.bind(mainMod .. " + D", hl.dsp.window.float({ action = "toggle" }))                  -- Плавающий режим вкл/выкл
hl.bind(mainMod .. " + F", hl.dsp.window.fullscreen({ mode = "fullscreen", action = "toggle" })) -- Полноэкранный режим

-- [Навигация]
hl.bind(mainMod .. " + J", hl.dsp.focus({ direction = "left" }))                -- Фокус влево
hl.bind(mainMod .. " + L", hl.dsp.focus({ direction = "right" }))               -- Фокус вправо
hl.bind(mainMod .. " + I", hl.dsp.focus({ direction = "up" }))                  -- Фокус вверх
hl.bind(mainMod .. " + K", hl.dsp.focus({ direction = "down" }))                -- Фокус вниз

-- [Мышь]
hl.bind(mainMod .. " + mouse_down", hl.dsp.focus({ workspace = "e+1" }))                -- Следующий рабочий стол
hl.bind(mainMod .. " + mouse_up",   hl.dsp.focus({ workspace = "e-1" }))                -- Предыдущий рабочий стол
hl.bind(mainMod .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true })            -- Двигать окно
hl.bind(mainMod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })            -- Менять размер окна



---------------- WORKSPACES ----------------
-- HDMI-A-1: 1-9, eDP-1: 10-18
-- [Рабочие столы]
for i = 1, 9 do
    hl.workspace_rule({ workspace = tostring(i),     monitor = "HDMI-A-1", default = (i == 1) })
    hl.workspace_rule({ workspace = tostring(i + 9), monitor = "eDP-1",    default = (i == 1) })

    hl.bind(mainMod .. " + " .. i,                hl.dsp.focus({ workspace = i }))              -- Рабочий стол на HDMI (1-9)
    hl.bind(mainMod .. " + SHIFT + " .. i,        hl.dsp.window.move({ workspace = i }))        -- Перенести окно на HDMI (1-9)
    hl.bind(mainMod .. " + CTRL + " .. i,         hl.dsp.focus({ workspace = i + 9 }))          -- Рабочий стол на ноуте (1-9)
    hl.bind(mainMod .. " + CTRL + SHIFT + " .. i, hl.dsp.window.move({ workspace = i + 9 }))    -- Перенести окно на ноут (1-9)
end

-- [Система]
hl.bind(mainMod .. " + slash", hl.dsp.exec_cmd("$HOME/.config/hypr/scripts/keybinds.sh"))   -- Список биндов (это окно)

-- [Музыка]
hl.bind("F12", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioStop", hl.dsp.exec_cmd("playerctl stop"), { locked = true })