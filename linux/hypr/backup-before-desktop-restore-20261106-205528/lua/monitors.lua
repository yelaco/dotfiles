-- Read nwg-displays / monitor-profile output and apply it through the Lua API.
local dir = os.getenv("HOME") .. "/.config/hypr/"
local function trim(s) return s:match("^%s*(.-)%s*$") end
local function entries(path, keyword, apply)
    local file = io.open(dir .. path, "r")
    if not file then return end
    for raw in file:lines() do
        local line = raw:gsub("#.*$", "")
        local key, value = line:match("^%s*([%w_]+)%s*=%s*(.-)%s*$")
        if key == keyword then
            local parts = {}
            for part in (value .. ","):gmatch("(.-),") do table.insert(parts, trim(part)) end
            apply(parts)
        end
    end
    file:close()
end
local function monitor(p)
    local spec = { output = p[1] }
    if p[2] == "disable" then
        spec.disabled = true
    else
        spec.mode, spec.position, spec.scale = p[2], p[3], tonumber(p[4]) or p[4]
        for i = 5, #p, 2 do
            local key = ({ bitdepth = "bitdepth", transform = "transform", mirror = "mirror", vrr = "vrr" })[p[i]]
            if key then spec[key] = tonumber(p[i + 1]) or p[i + 1] end
        end
    end
    hl.monitor(spec)
end
entries("monitors.conf", "monitor", monitor)
entries("UserConfigs/LaptopDisplay.conf", "monitor", monitor)
-- The old nstack/workspacelayout plugin is replaced with built-in layouts.
hl.workspace_rule({ workspace = "1", layout = "dwindle" })
hl.workspace_rule({ workspace = "2", layout = "master" })
entries("workspaces.conf", "workspace", function(p)
    local spec = { workspace = p[1] }
    for i = 2, #p do
        local key, value = p[i]:match("^([^:]+):(.*)$")
        if key == "monitor" then spec.monitor = value end
        if key == "default" or key == "persistent" then spec[key] = value == "true" end
    end
    hl.workspace_rule(spec)
end)
