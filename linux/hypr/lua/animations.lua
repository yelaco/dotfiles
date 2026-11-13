-- Keep the existing animation picker and presets working with the Lua API.
local path = os.getenv("HOME") .. "/.config/hypr/UserConfigs/UserAnimations.conf"
for raw in io.lines(path) do
    local line = raw:gsub("#.*$", "")
    local key, value = line:match("^%s*([%w_]+)%s*=%s*(.-)%s*$")
    if key == "enabled" then
        hl.config({ animations = { enabled = value == "yes" or value == "true" or value == "1" } })
    elseif key == "bezier" or key == "animation" then
        local parts = {}
        for part in (value .. ","):gmatch("(.-),") do
            table.insert(parts, part:match("^%s*(.-)%s*$"))
        end
        if key == "bezier" then
            hl.curve(parts[1], { type = "bezier", points = {
                { tonumber(parts[2]), tonumber(parts[3]) },
                { tonumber(parts[4]), tonumber(parts[5]) },
            } })
        else
            hl.animation({ leaf = parts[1], enabled = parts[2] == "1",
                speed = tonumber(parts[3]), bezier = parts[4], style = parts[5] })
        end
    end
end
