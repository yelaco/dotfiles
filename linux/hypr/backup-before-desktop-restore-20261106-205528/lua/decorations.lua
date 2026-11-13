local colors = { color0 = "rgb(3B3B3D)", color12 = "rgb(6C7A7D)", color15 = "rgb(CDD0CC)" }
local palette = io.open(os.getenv("HOME") .. "/.config/hypr/wallust/wallust-hyprland.conf", "r")
if palette then
    for line in palette:lines() do
        local name, value = line:match("^%s*%$(%w+)%s*=%s*(%S+)")
        if name then colors[name] = value end
    end
    palette:close()
end
-- Migrated for Hyprland 0.57.1. Edit this Lua file for future changes.
-- Removed obsolete options: 
hl.config({
    ["general.border_size"] = 2,
    ["general.gaps_in"] = 2,
    ["general.gaps_out"] = 4,
    ["general.col.active_border"] = colors.color12,
    ["general.col.inactive_border"] = "0x50000000",
    ["decoration.rounding"] = 10,
    ["decoration.active_opacity"] = 1.0,
    ["decoration.inactive_opacity"] = 1.0,
    ["decoration.fullscreen_opacity"] = 1.0,
    ["decoration.dim_inactive"] = false,
    ["decoration.dim_strength"] = 0.1,
    ["decoration.dim_special"] = 0.8,
    ["decoration.shadow.enabled"] = true,
    ["decoration.shadow.range"] = 3,
    ["decoration.shadow.render_power"] = 1,
    ["decoration.shadow.color"] = colors.color12,
    ["decoration.shadow.color_inactive"] = "0x50000000",
    ["decoration.blur.enabled"] = true,
    ["decoration.blur.size"] = 6,
    ["decoration.blur.passes"] = 2,
    ["decoration.blur.ignore_opacity"] = true,
    ["decoration.blur.new_optimizations"] = true,
    ["decoration.blur.special"] = true,
    ["decoration.blur.popups"] = true,
    ["group.col.border_active"] = colors.color15,
    ["group.groupbar.col.active"] = colors.color0
})
