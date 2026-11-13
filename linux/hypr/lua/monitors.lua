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
-- The original desktop keeps its monitor layout. Other machines auto-configure.
local function read(path)
    local f = io.open(path, "r")
    if not f then return "" end
    local value = f:read("*a"):match("^%s*(.-)%s*$")
    f:close()
    return value
end
local profile = read(dir .. "UserConfigs/machine-profile")
local desktop = read(dir .. "UserConfigs/desktop-machine-id")
local use_desktop = profile == "desktop" or
    (profile ~= "laptop" and desktop ~= "" and desktop == read("/etc/machine-id"))
if not use_desktop then
    hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })
    hl.workspace_rule({ workspace = "1", layout = "dwindle", default = true })
    return
end
entries("monitors.conf", "monitor", monitor)
entries("UserConfigs/LaptopDisplay.conf", "monitor", monitor)
-- Workspace defaults; the portrait display uses equal-height rows.
hl.workspace_rule({ workspace = "1", layout = "dwindle" })
hl.workspace_rule({ workspace = "2", layout = "lua:equal-rows" })
entries("workspaces.conf", "workspace", function(p)
    local spec = { workspace = p[1] }
    for i = 2, #p do
        local key, value = p[i]:match("^([^:]+):(.*)$")
        if key == "monitor" then spec.monitor = value end
        if key == "default" or key == "persistent" then spec[key] = value == "true" end
    end
    hl.workspace_rule(spec)
end)

-- Apply equal rows to every normal workspace shown on the portrait monitor.
hl.workspace_rule({ workspace = "m[DP-2] s[false]", layout = "lua:equal-rows" })
