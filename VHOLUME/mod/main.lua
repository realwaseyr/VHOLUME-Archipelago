local UEHelpers = require("UEHelpers")

local DIR = os.getenv("VHOLUME_AP_DIR") or (os.getenv("USERPROFILE") .. "\\VholumeAP")
-- If the log shows a map name that differs from the menu's level code, map it here.
local ALIASES = {} -- e.g. ["map_name"] = "conapt00"

local lastLevel, wasFinished, collected, savedName, safeGI, kicked

local function log(text) print("[VholumeAP] " .. text .. "\n") end

local known = {} -- every level code, so maps are named without a connected client
for level in ([[
    racetrack00 conapt00 conapt04 conapt05 admin conapt06
    conapt08 conapt09 conaptend sewers00 sewers01 roseau00
    dreamland laciudadbaja mechanisms01 mechanisms02 vestiges jungle01
    jungle02 dam openoffice00 showers00 foire joan00
    mucuslife00 mucuslife01 windfarm00 openoffice01 apogee00 apogee01
    apogee02 atago conapt00_inbounds og_conapt conapt05_lightsout easylife06
    ozempic01 ozempic06 ozempic08 pirouette portokalopita02 sewers02
    daurade tsukuba bajareverse mechanisms03 knopf fragment
    kreedz afterwork00 gironstraat dhust02 jetboil00 nightlife
    garbek00 mucuslife03 mucuslife07 windpipe streetlife00 streetlife01
    streetlife02 streetlife03
]]):gmatch("%S+") do known[level] = true end

local mapNames = {} -- map file name -> level code, read from the game's own level list

local function plain(text) return (text:lower():gsub("[^a-z0-9]", "")) end

local function assetName(path)
    return path:gsub("%.[^/]*$", ""):match("([^/]*)$"):lower()
end

local function exactCode(text)
    local wanted = plain(text)
    for level in pairs(known) do
        if plain(level) == wanted then return level end
    end
end

-- Fallback when the game's list has no answer. Names vary ("demo00_conapt00",
-- "gold_openoffice_00"), so underscores are ignored and the longest code wins.
local function guessCode(name)
    local text, words, best = plain(name), "_" .. name .. "_", nil
    for level in pairs(known) do
        local found
        if #level <= 5 then
            found = words:find("_" .. level .. "_", 1, true)
        else
            found = text:find(plain(level), 1, true)
        end
        if found and (not best or #level > #best) then best = level end
    end
    return best
end

local function code(path)
    local name = assetName(path)
    return ALIASES[name] or mapNames[name] or exactCode(name) or guessCode(name) or name
end

local function report(line)
    local f = io.open(DIR .. "\\finishes.txt", "a")
    if not f then return log("Cannot write to " .. DIR .. ". Start the Vholume Client first.") end
    f:write(line .. "\n")
    f:close()
    log("Sent " .. line)
end

local lastState, misses = nil, 0

-- nil when the client is not connected, so nothing is locked
local function readState()
    local f = io.open(DIR .. "\\state.txt", "r")
    if not f then
        -- The file can be unreadable for a moment while the client replaces it.
        misses = misses + 1
        if misses > 10 then lastState = nil end
        return lastState
    end
    misses = 0
    local state = {}
    for line in f:lines() do
        local name, open = line:match("^(.-)|(%d)")
        if name then state[name] = open == "1" end
    end
    f:close()
    if next(state) then lastState = state end
    return lastState
end


-- One failing step must not stop the others. Each distinct error is logged once.
local seenErrors = {}
local function step(what, fn, ...)
    local ok, result = pcall(fn, ...)
    if ok then return result end
    local message = what .. ": " .. tostring(result)
    if not seenErrors[message] then
        seenErrors[message] = true
        log("Error in " .. message)
    end
end

local mapsLoaded, mapTries = false, 0
local mapPaths = {} -- map file name (lower case) -> full package path
local stay = nil    -- the level just finished, to return to when the game moves on

-- The game opens a B-Side only after a pickup. While connected, the multiworld
-- item decides instead, so turn on the level list's own "unlock all" switch (in
-- memory only, never saved). Levels without their item stay blacked out.
local unlockOriginal
local function unlockBSides(connected)
    for _, list in pairs(FindAllOf("MapList") or {}) do
        if list:IsValid() and not list:GetFullName():find("Default__") then
            if unlockOriginal == nil then unlockOriginal = list.bUnlockAllForQA == true end
            local wanted = connected or unlockOriginal
            if list.bUnlockAllForQA ~= wanted then
                list.bUnlockAllForQA = wanted
                log("Game's own level locks " .. (wanted and "lifted" or "restored"))
            end
        end
    end
end

local function text(value) return value:ToString() end

local function readEntry(entry, lines)
    local path = text(entry.Level:GetObjectID():GetAssetPathName())
    local custom, short = text(entry.LevelCustomName), text(entry.MapShortCode)
    local name = assetName(path)
    if name == "" or name == "none" then return end
    mapPaths[name] = path:gsub("%.[^/]*$", "")
    local level = exactCode(custom) or exactCode(short) or exactCode(name) or guessCode(name)
    if level then mapNames[name] = level end
    lines[#lines + 1] = table.concat({ path, custom, short, level or "UNMATCHED" }, "|")
end

local function loadMapList()
    local lines = {}
    for _, list in pairs(FindAllOf("MapList") or {}) do
        for _, property in ipairs({ "LevelInfos", "SecondaryLevelInfos" }) do
            step("level list", function()
                list[property]:ForEach(function(_, elem) step("level list entry", readEntry, elem:get(), lines) end)
            end)
        end
    end
    if #lines == 0 then return end
    mapsLoaded = true
    local f = io.open(DIR .. "\\maps.txt", "w")
    if f then f:write(table.concat(lines, "\n") .. "\n") f:close() end
    log("Read " .. #lines .. " levels from the game's level list")
    for _, line in ipairs(lines) do log("Map " .. line) end
end

local function checkPickups(gi)
    local save = gi.SavedGame
    if not save:IsValid() then return end
    local name, now = save:GetFullName(), {}
    save.BSideCollectedMaps:ForEach(function(_, elem) now[elem:get():ToString()] = true end)
    -- The first read of a save is the baseline: old pickups are not sent.
    if name == savedName then
        for level in pairs(now) do
            if not collected[level] then report(code(level) .. "|pickup") end
        end
    end
    savedName, collected = name, now
end

local timersReady = false

local function setupTimers()
    for name, property in pairs({ APTimerTicks = "Timer", APLastTimerTicks = "LastLevelTimer" }) do
        RegisterCustomProperty({
            Name = name,
            Type = PropertyTypes.Int64Property,
            BelongsToClass = "/Script/Angelscript.NewVholumeGameInstance",
            OffsetInternal = { Property = property, RelativeOffset = 0 },
        })
    end
    timersReady = true
    log("Run timer ready")
end

local lastBefore, pending = 0, nil

local function startFinish(gi, level)
    pending = { level = level, wait = 5, timer = gi.APTimerTicks, before = lastBefore }
end

local function completeFinish(gi)
    pending.wait = pending.wait - 1
    if pending.wait > 0 then return end
    local run, last = pending, gi.APLastTimerTicks
    pending = nil
    -- Prefer the game's recorded time if this run changed it, else the run timer.
    local used = (last > 0 and last ~= run.before) and last or run.timer
    log(string.format("Finished %s: run timer %.3f, recorded %.3f, previous %.3f", run.level,
        run.timer / 1e7, last / 1e7, run.before / 1e7))
    report(string.format("%s|%.3f", run.level, used > 0 and used / 1e7 or -1))
end

local BLACK = { R = 0.03, G = 0.03, B = 0.03, A = 1.0 }
local WHITE = { R = 1.0, G = 1.0, B = 1.0, A = 1.0 }
local blacked, tileCount = {}, nil

local function paintTile(tile, state)
    if not tile:IsValid() then return false end
    local key = tile:GetFullName()
    if key:find("Default__") then return false end
    local name = tile.LevelName:GetText():ToString():lower():match("^%s*(.-)%s*$")
    local locked = state ~= nil and state[name] == false
    -- Only touch the widget when its state has to change.
    if locked and not blacked[key] then
        tile:SetColorAndOpacity(BLACK)
        tile:SetIsEnabled(false)
        blacked[key] = true
    elseif not locked and blacked[key] then
        tile:SetColorAndOpacity(WHITE)
        tile:SetIsEnabled(true)
        blacked[key] = nil
    end
    return true
end

-- Tiles are reused for other levels while the list updates. Repaint a tile when
-- it is handed a new level. Never hook the tile's Get_ functions: they run every
-- frame and drop the menu to about 1 fps.
local TILE_EVENT = "/Game/UI/Elements/Widget_LevelTile.Widget_LevelTile_C:OnListItemObjectSet"
local hooked = false

local function onTile(context)
    local tile = context:get()
    step("tile repaint", paintTile, tile, lastState)
    -- The tile's text can update just after this event, so check once more.
    ExecuteInGameThread(function() step("tile repaint", paintTile, tile, lastState) end)
end

local function hookTiles()
    if not hooked and pcall(RegisterHook, TILE_EVENT, onTile) then
        hooked = true
        log("Hooked tile updates")
    end
end

local tiles = {}

local function scanTiles()
    local count = 0
    tiles = {}
    for _, tile in pairs(FindAllOf("Widget_LevelTile_C") or {}) do
        if step("level tile", paintTile, tile, lastState) then
            count = count + 1
            tiles[count] = tile
        end
    end
    if count > 0 then hookTiles() end
    if count > 0 and count ~= tileCount then
        log("Found " .. count .. " level tiles")
        tileCount = count
    end
end

-- Bronze, Silver and Gold are read from the rows of the game's leaderboard panel
-- (TAB). The row's own Blueprint function looks the time up for the current map.
local timesSent, timeTries = false, 0
local seenRows, oldRows = {}, {} -- rows present in this level / left over from earlier ones

local function parseTime(text)
    -- the game writes minutes:seconds:milliseconds, as in 00:38:750
    local m, s, ms = text:match("(%d+):(%d+):(%d+)")
    if m then return tonumber(m) * 60 + tonumber(s) + tonumber(ms) / 1000 end
    local minutes, rest = text:match("(%d+):(%d+%.?%d*)")
    if minutes then return tonumber(minutes) * 60 + tonumber(rest) end
    return tonumber(text:match("%d+%.%d+"))
end

local function sendTimes(level)
    local found, raw = {}, {}
    for _, row in pairs(FindAllOf("Widget_DevtimeRow_C") or {}) do
        -- only live widgets, not the Blueprint's templates
        local name = row:IsValid() and row:GetFullName()
        if name and name:find("/Engine/Transient", 1, true) then seenRows[name] = true end
        if name and name:find("/Engine/Transient", 1, true) and not oldRows[name] then
            local text = step("leaderboard function", function() return row:Get_Time_Text():ToString() end)
            if not text or not parseTime(text) then
                text = step("leaderboard text", function() return row.Time:GetText():ToString() end)
            end
            raw[#raw + 1] = "'" .. tostring(text) .. "'"
            local value = text and parseTime(text)
            if value and value > 0 then found[value] = true end
        end
    end
    local times = {}
    for value in pairs(found) do times[#times + 1] = value end
    if timesSent then return end
    if #times ~= 3 then
        if timeTries == 10 then
            log("No medal times yet (" .. #raw .. " leaderboard rows: " .. table.concat(raw, ", ") .. "). Press TAB.")
        end
        return
    end
    table.sort(times, function(a, b) return a > b end)
    timesSent = true
    log("Leaderboard rows: " .. table.concat(raw, ", "))
    report(string.format("%s|times|%.3f|%.3f|%.3f|0", level, times[1], times[2], times[3]))
end

-- Pickups: compare the player's path with each collectible's box. This needs no
-- game event and works for pickups that are already in the save.
local pickups, pickupSent, previous = {}, false, nil

local function point(v) return { x = v.X, y = v.Y, z = v.Z } end

-- Easter eggs share the B-Side pickup's class. Only the collectible's type, a
-- value of the game's ECollectibleType, tells them apart.
local skipped = {}

local function collectibleType(actor)
    local found
    actor:GetClass():ForEachProperty(function(property)
        local ok, name = pcall(function() -- only enum properties have GetEnum
            local enum = property:GetEnum()
            if enum:GetFName():ToString() ~= "ECollectibleType" then return nil end
            return enum:GetNameByValue(actor[property:GetFName():ToString()]):ToString()
        end)
        if ok and name then found = name return true end
    end)
    return found
end

local function findPickups()
    for _, actor in pairs(FindAllOf("Pickup") or {}) do
        if actor:IsValid() and not actor:GetFullName():find("Default__") then
            step("pickup position", function()
                local full = actor:GetFullName()
                if skipped[full] then return end
                local kind = step("collectible type", collectibleType, actor)
                if kind and kind:find("::EE") then
                    skipped[full] = true
                    return log("Ignoring easter egg (" .. kind .. ")")
                end
                log("Collectible type: " .. tostring(kind))
                local box = actor.BoxTrigger
                local centre = point(box:K2_GetComponentLocation())
                local extent = point(box:GetScaledBoxExtent())
                pickups[#pickups + 1] = { centre = centre, reach = math.max(extent.x, extent.y) + 60,
                    height = extent.z + 110, closest = math.huge }
                log(string.format("Pickup at %.0f %.0f %.0f, size %.0f %.0f %.0f",
                    centre.x, centre.y, centre.z, extent.x, extent.y, extent.z))
            end)
        end
    end
end

local function watchPickups(pawn)
    local here = point(pawn:K2_GetActorLocation())
    local from = previous or here
    previous = here
    local dx, dy, dz = here.x - from.x, here.y - from.y, here.z - from.z
    local length = dx * dx + dy * dy + dz * dz
    if length > 3000 * 3000 then from, length = here, 0 end -- respawn or teleport
    for _, p in ipairs(pickups) do
        local c, t = p.centre, 0
        if length > 0 then
            t = ((c.x - from.x) * dx + (c.y - from.y) * dy + (c.z - from.z) * dz) / length
            t = math.max(0, math.min(1, t))
        end
        local ox, oy, oz = from.x + t * dx - c.x, from.y + t * dy - c.y, from.z + t * dz - c.z
        local flat = math.sqrt(ox * ox + oy * oy)
        p.closest = math.min(p.closest, math.sqrt(flat * flat + oz * oz))
        if not pickupSent and flat <= p.reach and math.abs(oz) <= p.height then
            pickupSent = true
            log("Pickup touched in " .. lastLevel)
            report(lastLevel .. "|pickup")
        end
    end
end

local function leaveLevel()
    for _, p in ipairs(pickups) do
        log(string.format("Closest you came to the pickup: %.0f units", p.closest))
    end
    pickups, pickupSent, previous = {}, false, nil
end

-- DeathLink. A death or reset shows as the pawn's respawn counter rising, or the
-- run timer starting over on the same map.
local run = nil -- what the current attempt looked like on the last tick
local quiet = 0 -- ticks during which further signs belong to the same death

local function watchDeaths(pawn, gi, map, level)
    if quiet > 0 then quiet = quiet - 1 end
    if not timersReady then return end
    local now = { map = map, pawn = pawn:GetFullName(), time = gi.APTimerTicks / 1e7,
        respawns = tonumber(pawn.RespawnCount) or 0 }
    local reason
    if run and run.map == map then
        if run.pawn == now.pawn and now.respawns > run.respawns then
            reason = "respawned"
        elseif run.time > 1 and now.time < run.time - 0.5 then
            reason = "timer started over"
        end
    end
    run = now
    if reason and quiet == 0 then
        quiet = 30
        log("Death or reset on " .. level .. " (" .. reason .. ")")
        report(level .. "|death")
    end
end

-- Lap tracks (tsukuba and the like) never set the finished flag. Crossing the
-- line starts the run timer over while you keep running; a reset or death also
-- starts it over, but moves you to the start and stops you.
local lap = nil -- what the attempt looked like on the last tick

local function watchLaps(pawn, gi, level)
    if not timersReady then return end
    if not gi.bIsLapMode then lap = nil return end
    local at, velocity = pawn:K2_GetActorLocation(), pawn:GetVelocity()
    local now = { level = level, timer = gi.APTimerTicks / 1e7, recorded = gi.APLastTimerTicks / 1e7,
        x = at.X, y = at.Y, z = at.Z }
    local last = lap
    lap = now
    if not last or last.level ~= level then
        log("Lap track: " .. level)
        return
    end
    if not (last.timer > 5 and now.timer < last.timer - 0.5) then return end

    local moved = math.sqrt((now.x - last.x) ^ 2 + (now.y - last.y) ^ 2 + (now.z - last.z) ^ 2)
    local speed = math.sqrt(velocity.X ^ 2 + velocity.Y ^ 2)
    local recorded = now.recorded > 0 and math.abs(now.recorded - last.recorded) > 0.001
        and math.abs(now.recorded - last.timer) < 1
    local completed = recorded or (moved < 1000 and speed > 200)
    log(string.format("Timer restarted on %s: was %.3f, recorded %.3f, moved %.0f, speed %.0f: %s",
        level, last.timer, now.recorded, moved, speed, completed and "lap completed" or "reset"))
    if completed then
        -- without a recorded time, use the last reading and round against the player
        report(string.format("%s|%.3f", level, recorded and now.recorded or last.timer + 0.1))
        run, quiet = nil, 30 -- a new lap is not a death
    end
end

-- Traps sent by other players. They wait until you are playing a level; a timed
-- trap of a kind already running adds its time to it.
local TRAP_TICKS = 200 -- about 20 seconds
local SPEED = 2800     -- walking speed under the speed trap
local EGG_GRAVITY = 0.5 -- what the gravity easter egg sets (normally 2.2)
local trapQueue, trapsStarted = {}, {}
local timed = {}       -- kind -> ticks left
local levelTicks = 0
local saved = {}       -- the current pawn's normal values

-- The game keeps re-applying the FOV from your settings, so the view trap changes
-- that setting for a while. Your own value is kept in fov.txt until it is put
-- back, even if the game closes in the middle of the trap.
local viewApplied = false

local function lowestFov()
    local slider = StaticFindObject("/Game/UI/Widget_FOVSlider.Widget_FOVSlider_C:WidgetTree.Slider_111")
    if slider and slider:IsValid() then
        local low, high = slider.MinValue, slider.MaxValue
        log("FOV slider range " .. tostring(low) .. " to " .. tostring(high))
        if low >= 30 and low <= 100 then return low end
    end
    return 60
end

local function restoreView(gi)
    local f = io.open(DIR .. "\\fov.txt", "r")
    if not f then viewApplied = false return end
    local value = tonumber(f:read("*l") or "")
    f:close()
    local save = gi.SavedGame
    if not save:IsValid() then return end
    if value then save.CameraFOV = value log("Your FOV is back to " .. value) end
    os.remove(DIR .. "\\fov.txt")
    viewApplied = false
end

local function applyView(gi)
    if viewApplied then return end
    local save = gi.SavedGame
    local normal, low = save.CameraFOV, lowestFov()
    local f = io.open(DIR .. "\\fov.txt", "w")
    if not f then return end
    f:write(tostring(normal))
    f:close()
    save.CameraFOV = low
    viewApplied = true
    log("FOV " .. tostring(normal) .. " changed to " .. tostring(low))
end

local function readTraps()
    trapQueue = {}
    local f = io.open(DIR .. "\\traps.txt", "r")
    if not f then return end
    for line in f:lines() do
        local key, kind = line:match("^([^|]+)|(%a+)")
        if key and not trapsStarted[key] then trapQueue[#trapQueue + 1] = { key = key, kind = kind } end
    end
    f:close()
end

local function applyTimed(pawn, gi)
    local name = pawn:GetFullName()
    if saved.pawn ~= name then saved = { pawn = name } end

    if timed.slow then
        saved.dilated = true
        pawn.CustomTimeDilation = 0.5
    elseif saved.dilated then
        saved.dilated = nil
        pawn.CustomTimeDilation = 1
    end

    -- Raise the limits, then push the current velocity so the gain is immediate.
    step("speed trap", function()
        if timed.speed then
            local movement = pawn.CharacterMovement
            saved.speed = saved.speed or { accel = movement.MaxAcceleration, walk = movement.MaxWalkSpeed }
            local v = movement.Velocity
            local flat = math.sqrt(v.X * v.X + v.Y * v.Y)
            -- never cap below the speed already carried, so momentum can go past SPEED
            local limit = math.max(SPEED, flat)
            movement.MaxAcceleration = saved.speed.accel * 5
            movement.MaxWalkSpeed = limit
            -- the game sets the walk speed from these, so raise them too
            step("speed trap game values", function()
                local parkour = pawn.ParkourMovement
                saved.parkour = saved.parkour or { sprint = parkour.SprintSpeed, walk = parkour.InitialWalkSpeed }
                parkour.SprintSpeed, parkour.InitialWalkSpeed = SPEED, SPEED
            end)
            local input = movement:GetCurrentAcceleration()
            if input.X * input.X + input.Y * input.Y > 1 and flat > 50 and flat < SPEED then
                local scale = math.min(flat * 1.25 + 200, SPEED) / flat
                movement.Velocity = { X = v.X * scale, Y = v.Y * scale, Z = v.Z }
            end
        elseif saved.speed then
            pawn.CharacterMovement.MaxAcceleration = saved.speed.accel
            pawn.CharacterMovement.MaxWalkSpeed = saved.speed.walk
            if saved.parkour then
                pawn.ParkourMovement.SprintSpeed = saved.parkour.sprint
                pawn.ParkourMovement.InitialWalkSpeed = saved.parkour.walk
            end
            saved.speed, saved.parkour = nil, nil
        end
    end)

    -- Same change as the game's gravity easter egg: its gravity (the value wall
    -- runs return to) and its flag. A gravity of 0 is the game's own, so leave it.
    step("gravity trap", function()
        local parkour, movement = pawn.ParkourMovement, pawn.CharacterMovement
        if timed.gravity then
            saved.gravity = saved.gravity or { initial = parkour.InitialGravity, egg = pawn.bIsInGravityEasterEgg == true }
            parkour.InitialGravity = EGG_GRAVITY
            pawn.bIsInGravityEasterEgg = true
            if movement.GravityScale > EGG_GRAVITY then movement.GravityScale = EGG_GRAVITY end
        elseif saved.gravity then
            parkour.InitialGravity = saved.gravity.initial
            pawn.bIsInGravityEasterEgg = saved.gravity.egg
            if movement.GravityScale > 0 then movement.GravityScale = saved.gravity.initial end
            saved.gravity = nil
        end
    end)

    step("view trap", function()
        if timed.view then applyView(gi) elseif viewApplied then restoreView(gi) end
    end)
end

-- Returns true when a trap has just reloaded or left the level.
local function runTraps(pawn, pc, statics, map, gi)
    levelTicks = levelTicks + 1
    if levelTicks < 20 then return end -- let the level finish loading
    if levelTicks % 10 == 0 then
        readTraps()
        local trap = table.remove(trapQueue, 1)
        if trap then
            trapsStarted[trap.key] = true
            report(trap.key .. "|trapdone")
            log("Trap: " .. trap.kind)
            if trap.kind == "restart" or trap.kind == "kick" then
                levelTicks, stay, run = 0, nil, nil -- a trap is not your death
                local target = trap.kind == "kick" and "/Game/Levels/MainMenu" or mapPaths[map:lower()] or map
                statics:OpenLevel(pc, FName(target), true, "")
                return true
            end
            timed[trap.kind] = (timed[trap.kind] or 0) + TRAP_TICKS
        end
    end
    for kind, left in pairs(timed) do timed[kind] = left > 1 and left - 1 or nil end
    applyTimed(pawn, gi)
end

-- A DeathLink from another player restarts the level you are playing.
local lastDeathLink = nil
local function checkDeathLink(pc, statics, map)
    local f = io.open(DIR .. "\\death.txt", "r")
    if not f then return end
    local line = f:read("*l")
    f:close()
    if not line or line == lastDeathLink then return end
    local stamp = tonumber(line:match("^(%d+)"))
    lastDeathLink = line
    if not stamp or os.time() - stamp > 5 then return end -- arrived while not playing
    log("DeathLink received")
    levelTicks, stay, run, quiet = 0, nil, nil, 30
    statics:OpenLevel(pc, FName(mapPaths[map:lower()] or map), true, "")
    return true
end

local cachedGI, ticks, lastBeat = nil, 0, 0

local function heartbeat()
    if os.time() == lastBeat then return end
    lastBeat = os.time()
    local f = io.open(DIR .. "\\heartbeat.txt", "w")
    if f then f:write(tostring(lastBeat)) f:close() end
end

local function tick()
    ticks = ticks + 1
    heartbeat()
    if not cachedGI or not cachedGI:IsValid() then cachedGI = FindFirstOf("NewVholumeGameInstance") end
    local gi = cachedGI
    local pc = UEHelpers.GetPlayerController()
    if not gi or not gi:IsValid() or not pc or not pc:IsValid() then return end
    if not timersReady then step("run timer", setupTimers) end
    if pending then step("finish time", completeFinish, gi) end
    local state = readState()
    -- Only scan for tiles while a menu is up, to avoid hitches during a run.
    if pc.bShowMouseCursor or lastLevel == "mainmenu" then
        if ticks % 10 == 0 or #tiles == 0 and ticks % 3 == 0 then
            step("black-out", scanTiles)
        else
            for _, tile in ipairs(tiles) do step("level tile", paintTile, tile, state) end
        end
    else
        tiles = {}
    end
    if not state then savedName = nil end
    if ticks % 10 == 1 then step("level locks", unlockBSides, state ~= nil) end
    if not mapsLoaded and mapTries < 10 and ticks % 20 == 1 then
        mapTries = mapTries + 1
        step("level list", loadMapList)
    end

    local name = gi:GetFullName()
    if state and safeGI ~= name then
        safeGI = name
        step("no-submit mode", function() gi:SetNoSubmitMode(true) end)
    end

    local statics = StaticFindObject("/Script/Engine.Default__GameplayStatics")
    local map = statics:GetCurrentLevelName(pc, true):ToString()
    local level = code(map)
    if level ~= lastLevel then
        log("Level: " .. level .. " (map " .. map .. ")")
        lastLevel, wasFinished, kicked = level, false, false
        step("leaving level", leaveLevel)
        for name in pairs(seenRows) do oldRows[name] = true end
        seenRows = {}
        timesSent, timeTries = false, 0
        levelTicks = 0
        lap = nil
        skipped = {}
        if level == "mainmenu" then run = nil end
        step("restoring FOV", restoreView, gi)
        local f = io.open(DIR .. "\\current.txt", "w")
        if f then f:write(level) f:close() end
    end
    if not state then
        -- Not connected: nothing is locked or sent, but medal times are still collected.
        if level ~= "mainmenu" and ticks % 10 == 0 then
            timeTries = timeTries + 1
            if timeTries <= 30 then step("medal times", sendTimes, level) end
        end
        return
    end
    if stay then
        if level == "mainmenu" or ticks - stay.tick > 600 or map == stay.map and stay.left then
            stay = nil -- back on the finished level, or the player went elsewhere
        elseif map ~= stay.map then
            stay.left = true
        end
        if stay and stay.left and known[level] then -- the game has loaded a different level
            if not stay.sent then
                stay.sent = true
                log("Returning to " .. stay.map)
                statics:OpenLevel(pc, FName(mapPaths[stay.map:lower()] or stay.map), true, "")
            end
            return
        end
    end
    step("pickups", checkPickups, gi)
    if state[level] == nil then return end

    if not state[level] then
        if not kicked then
            log(level .. " is locked, returning to the menu")
            kicked = true
            statics:OpenLevel(pc, FName("/Game/Levels/MainMenu"), true, "")
        end
        return
    end

    local pawn = pc.Pawn
    if not pawn:IsValid() then return end
    if ticks % 10 == 0 then
        timeTries = timeTries + 1
        if timeTries <= 30 then step("medal times", sendTimes, level) end
        if #pickups == 0 and timeTries <= 10 then step("find pickups", findPickups) end
    end
    step("pickup check", watchPickups, pawn)
    if pawn.bIsFinished ~= true then
        if step("death link", checkDeathLink, pc, statics, map) then return end
        step("lap watch", watchLaps, pawn, gi, level) -- before the death watch: a lap restarts the timer
        step("death watch", watchDeaths, pawn, gi, map, level)
        if step("traps", runTraps, pawn, pc, statics, map, gi) then return end
    else
        run = nil -- restarting after a finish is not a death
    end

    local finished = pawn.bIsFinished == true
    if finished and not wasFinished then
        step("finish", startFinish, gi, level)
        stay = { map = map, tick = ticks }
    elseif not finished then
        if stay and not stay.left then stay = nil end -- a new run on the same level
        if timersReady then lastBefore = gi.APLastTimerTicks end
    end
    wasFinished = finished
end

local queued = false
LoopAsync(100, function()
    if not queued then
        queued = true
        ExecuteInGameThread(function()
            step("tick", tick)
            queued = false
        end)
    end
    return false
end)
log("Loaded version 0.17.8. Bridge folder: " .. DIR)
