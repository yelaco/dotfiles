-- Hyprland 0.57.1 configuration. Legacy .conf files are kept as migration references.
-- Desktop app defaults are set in UserConfigs/user_defaults.lua.
local config_dir = (os.getenv("XDG_CONFIG_HOME") or (os.getenv("HOME") .. "/.config")) .. "/hypr"
for _, name in ipairs({ "startup", "settings", "decorations", "animations", "layouts", "monitors", "rules", "keybinds" }) do
    dofile(config_dir .. "/lua/" .. name .. ".lua")
end
