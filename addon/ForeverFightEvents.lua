-- Passive Forever combat log. GUIDs exist only for the active encounter.
local _, AO = ...
if AO.family ~= "forever" then return end

local logEvent = "COMBAT_LOG_EVENT_UNFILTERED"
local categories = {
    SPELL_DAMAGE="ability_damage", SPELL_PERIODIC_DAMAGE="periodic_damage",
    RANGE_DAMAGE="ranged_damage", SPELL_BUILDING_DAMAGE="ability_damage",
    DAMAGE_SHIELD="ability_damage", DAMAGE_SPLIT="ability_damage",
}
local misses = {MISS=true, DODGE=true, PARRY=true, BLOCK=true, EVADE=true, IMMUNE=true,
    DEFLECT=true, ABSORB=true, RESIST=true, REFLECT=true, MISFIRE=true}

local function public(v)
    assert(not issecretvalue or not issecretvalue(v))
    return v
end
local function text(v)
    assert(type(public(v)) == "string" and #v > 0 and #v <= 256)
    return v
end
local function integer(n)
    assert(type(n) == "number" and n >= 0 and n <= 9007199254740991 and n % 1 == 0)
    return n
end
local function flag(v)
    assert(v == nil or type(v) == "boolean")
    return v
end
local function now()
    local t = public(GetTime())
    assert(type(t) == "number" and t >= 0 and t < math.huge)
    return t
end
local function elapsed(f)
    local ms = math.floor((now() - f.start) * 1000 + 0.5)
    assert(ms >= f.row.first_ms and ms <= 600000)
    return ms
end

-- Eleven common CLEU fields. Swing hit flags are at 18, 19 and 21.
local function record(f, ...)
    local kind = text(select(2, ...))
    -- Successful casts may have no destination. They never count as hits or targets.
    if kind == "SPELL_CAST_SUCCESS" then
        if not f.row.casts or f.row.cast_limit then return end
        local ok = pcall(function(source, id)
            if text(source) ~= f.player then return end
            if f.castCount == 64 then f.row.cast_limit = true; return end
            id = integer(public(id))
            assert(id > 0 and id <= 2147483647)
            local at = elapsed(f)
            assert(at >= f.lastCast)
            f.castCount, f.lastCast = f.castCount+1, at
            f.row.casts[tostring(f.castCount)] = {id=id, ms=at}
        end, select(4, ...), select(12, ...))
        if not ok then f.row.casts = nil end
        return
    end
    local field = categories[kind]
    if not field and kind ~= "SPELL_MISSED" and kind ~= "SWING_DAMAGE" and kind ~= "SWING_MISSED" then return end
    if text(select(4, ...)) ~= f.player then return end
    for i = 1, select("#", ...) do public(select(i, ...)) end
    local r, target = f.row, text(select(8, ...))
    if not f.seen[target] then
        assert(r.targets < 4096)
        f.seen[target], r.targets = true, r.targets + 1
    end
    if kind == "SPELL_MISSED" then
        -- Keep failures separate. A spell can miss on every attempt.
        local id, reason = integer(select(12, ...)), select(15, ...)
        assert(id > 0 and id <= 2147483647 and misses[reason])
        local key = string.format("%.0f", id)
        local bucket = r.failures[key]
        if not bucket then
            f.failedRanks = f.failedRanks + 1
            assert(f.failedRanks <= 64)
            bucket = {}
            r.failures[key] = bucket
        end
        bucket[reason] = (bucket[reason] or 0) + 1
        assert(bucket[reason] <= 1000000)
        return
    end
    if field then
        local id, amount = integer(select(12, ...)), integer(select(15, ...))
        assert(id > 0 and id <= 2147483647)
        local key = string.format("%.0f", id)
        if not r.spells[key] then
            f.count = f.count + 1
            assert(f.count <= 64)
        end
        -- The spell damage suffix starts at 15. The critical flag is at 21.
        local part = kind == "SPELL_DAMAGE" and "direct" or
                     kind == "SPELL_PERIODIC_DAMAGE" and "periodic" or
                     kind == "RANGE_DAMAGE" and "ranged" or "other"
        local details = r.hits[key] or {}
        r.hits[key] = details
        local bucket = details[part] or {count=0, critical=0, damage=0}
        details[part] = bucket
        if part == "direct" or part == "periodic" then
            assert(select("#", ...) >= 21)
            if flag(select(21, ...)) then bucket.critical = bucket.critical + 1 end
        end
        bucket.count = bucket.count + 1
        bucket.damage = integer(bucket.damage + amount)
        r.spells[key] = integer((r.spells[key] or 0) + amount)
        r[field] = integer(r[field] + amount)
        return
    end
    local amount, critical, glancing = 0, false, false
    if kind == "SWING_MISSED" then
        assert(select("#", ...) >= 13 and misses[select(12, ...)])
        if flag(select(13, ...)) then return end
        r.missed = r.missed + 1
    else
        assert(select("#", ...) >= 21)
        amount = integer(select(12, ...)) -- Raw damage, including overkill.
        critical, glancing = flag(select(18, ...)), flag(select(19, ...))
        assert(not (critical and glancing))
        if flag(select(21, ...)) then
            r.offhand_damage = integer(r.offhand_damage + amount)
            return
        end
    end
    if r.swings == 0 then r.first_ms = elapsed(f) end
    r.swings = r.swings + 1
    r.swing_damage = integer(r.swing_damage + amount)
    if critical then r.critical = r.critical + 1 end
    if glancing then r.glancing = r.glancing + 1 end
end

function AO.NewFightObserver(context, publish, notify)
    assert(type(CombatLogGetCurrentEventInfo) == "function", "Fight events unavailable")
    local frame = CreateFrame("Frame")
    local fight, stopped
    local function stop()
        stopped, fight = true, nil
        frame:SetScript("OnEvent", nil)
        frame:UnregisterAllEvents()
    end
    local function handle(event)
        if event == "PLAYER_TALENT_UPDATE" or event == "TRAIT_CONFIG_UPDATED" then
            context("talents")
        elseif event == "PLAYER_REGEN_DISABLED" then
            assert(not fight)
            local token = public(context("start"))
            assert(type(token) == "string" and token ~= "")
            fight = {token=token, player=text(UnitGUID("player")), start=now(), seen={}, count=0, failedRanks=0, castCount=0, lastCast=0,
                row={swings=0, missed=0, critical=0, glancing=0, first_ms=0, targets=0,
                    swing_damage=0, offhand_damage=0, ability_damage=0, periodic_damage=0,
                    ranged_damage=0, spells={}, hits={}, casts={}, failures={}}}
        elseif not fight then
            return
        elseif event == logEvent then
            record(fight, CombatLogGetCurrentEventInfo())
        elseif event == "PLAYER_REGEN_ENABLED" then
            local f = fight
            fight = nil
            f.row.duration_ms = elapsed(f)
            assert(not public(InCombatLockdown()) and public(context("end")) == f.token)
            assert(text(UnitGUID("player")) == f.player and f.row.duration_ms > 0 and f.row.targets > 0)
            if f.lastCast > f.row.duration_ms then
                f.row.casts, f.row.cast_limit = nil, nil
            end
            if not stopped then publish(f.row) end
        else
            error("Interrupted")
        end
    end
    local function onEvent(_, event)
        if stopped then return end
        if not pcall(handle, event) then
            fight = nil
            pcall(notify, "Fight discarded. Start a new fight.")
        end
    end
    local ok = pcall(function()
        for _, event in ipairs({"PLAYER_REGEN_DISABLED", "PLAYER_REGEN_ENABLED", logEvent,
                "PLAYER_EQUIPMENT_CHANGED", "PLAYER_ENTERING_WORLD", "PLAYER_LEAVING_WORLD"}) do
            assert(frame:RegisterEvent(event) ~= false)
        end
        for _, event in ipairs({"PLAYER_TALENT_UPDATE","TRAIT_CONFIG_UPDATED"}) do
            pcall(frame.RegisterEvent,frame,event)
        end
        frame:SetScript("OnEvent", onEvent)
    end)
    if not ok then
        stop()
        error("Fight events unavailable")
    end
    return stop
end
