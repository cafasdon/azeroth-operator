-- Run in isolation, next to the packaged ForeverFightEvents.lua.
local AO = {family="forever"}
local loadObserver = assert(loadfile("ForeverFightEvents.lua"))
local other = {family="retail"}
loadObserver("AzerothOperator", other)
assert(not other.NewFightObserver)
loadObserver("AzerothOperator", AO)

local frame, clock, locked, token, player, secret, failRegistration
local log = "COMBAT_LOG_EVENT_UNFILTERED"
local start, finish = "PLAYER_REGEN_DISABLED", "PLAYER_REGEN_ENABLED"
local rows, notices, phases = {}, {}, {}
local unpack = unpack or table.unpack
secret = {}
function issecretvalue(v) return v == secret end
function UnitGUID(unit) assert(unit == "player"); return player end
function InCombatLockdown() return locked end
function GetTime() return clock end
function CreateFrame(kind)
    assert(kind == "Frame")
    frame = {events={}}
    function frame:RegisterEvent(event)
        if failRegistration == event then return false end
        self.events[event] = true
    end
    function frame:UnregisterAllEvents() self.events = {} end
    function frame:SetScript(name, fn) assert(name == "OnEvent"); self.fn = fn end
    return frame
end
local function fire(event)
    assert(frame.events[event])
    frame.fn(frame, event)
end
local function emit(kind, source, target, ...)
    local args, n = {...}, select("#", ...)
    function CombatLogGetCurrentEventInfo()
        return clock, kind, false, source, "Source", 1, 0, target, "Destination", 2, 0, unpack(args, 1, n)
    end
    fire(log)
end
function CombatLogGetCurrentEventInfo() error("unavailable") end
local function open()
    return AO.NewFightObserver(function(phase)
        phases[#phases+1] = phase
        return token
    end, function(row)
        assert(not locked)
        rows[#rows+1] = row
    end, function(message) notices[#notices+1] = message end)
end
failRegistration = log
assert(not pcall(open) and not next(frame.events) and not frame.fn)
failRegistration = nil
local stop = open()
local function begin()
    clock, locked, token, player = 15, true, "stable", "Player-1"
    fire(start)
end
local function done(seconds)
    locked, clock = false, 15 + seconds
    fire(finish)
end
local function hit(amount, crit, glance, offhand)
    emit("SWING_DAMAGE", player, "Dummy", amount, 7, 1, nil, nil, nil, crit, glance, nil, offhand)
end
local function spell(id, amount)
    emit("SPELL_DAMAGE", player, "Dummy", id, "Name", 2, amount, 0, 2, 0, 0, 0, true)
end
fire(log)
fire(finish)
assert(#notices == 0 and #rows == 0)
begin()
emit("SPELL_CAST_SUCCESS", player, nil, 8)
emit("SPELL_CAST_SUCCESS", "Pet", nil, 999)
clock = 15.1
emit("SPELL_CAST_SUCCESS", player, "Other", 9)
emit("SWING_DAMAGE", "Pet", "Other", -1)
hit(11, true, nil, true)
emit("SWING_MISSED", player, "Offhand", "PARRY", true)
clock = 15.125
emit("SWING_MISSED", player, "Miss", "DODGE", nil)
clock = 16
hit(45, true, false, false)
hit(20, nil, true, nil)
spell(100, 13)
emit("SPELL_MISSED", player, "Dummy", 100, "Name", 2, "RESIST")
emit("SPELL_MISSED", player, "Dummy", 100, "Name", 2, "RESIST")
emit("SPELL_MISSED", player, "Dummy", 100, "Name", 2, "ABSORB")
emit("SPELL_MISSED", player, "Other", 102, "Name", 2, "MISS")
emit("SPELL_MISSED", "Pet", "Other", 999, "Name", 2, "MISS")
emit("SPELL_PERIODIC_MISSED", player, "Other", 100, "Name", 2, "MISS")
emit("SPELL_PERIODIC_DAMAGE", player, "Dummy", 100, "Name", 2, 7, 0, 2, 0, 0, 0, nil)
emit("RANGE_DAMAGE", player, "Dummy", 101, "Shot", 1, 33)
done(2.25)
fire(finish)
assert(#rows == 1 and #notices == 0 and table.concat(phases, ",") == "start,end")
local expected = {duration_ms=2250, swings=3, missed=1, critical=1, glancing=1,
    casts={["1"]={id=8,ms=0},["2"]={id=9,ms=100}},
    failures={["100"]={RESIST=2,ABSORB=1},["102"]={MISS=1}},
    first_ms=125, targets=4, swing_damage=65, offhand_damage=11, ability_damage=13,
    periodic_damage=7, ranged_damage=33, spells={["100"]=20, ["101"]=33},
    hits={["100"]={direct={count=1,critical=1,damage=13},periodic={count=1,critical=0,damage=7}},
          ["101"]={ranged={count=1,critical=0,damage=33}}}}
local function equal(a, b)
    for k,v in pairs(a) do
        if type(v) == "table" then equal(v, b[k]) else assert(b[k] == v, k) end
    end
    for k in pairs(b) do assert(a[k] ~= nil, k) end
end
equal(rows[1], expected)
local function discard(action)
    local n, r = #notices, #rows
    begin()
    hit(14)
    action()
    done(2)
    assert(#notices == n+1 and #rows == r and notices[n+1] == notices[1])
end
for _, event in ipairs({start, "PLAYER_EQUIPMENT_CHANGED", "PLAYER_ENTERING_WORLD",
                        "PLAYER_LEAVING_WORLD"}) do
    discard(function() fire(event) end)
end
discard(function() player = "Other" end)
discard(function() token = "changed" end)
discard(function() token = secret end)
discard(function() fire(finish) end)
discard(function() done(0) end)
discard(function() done(601) end)
discard(function() hit(secret) end)
discard(function() hit(0/0) end)
discard(function() hit(-1) end)
discard(function() hit(1, 1) end)
discard(function() hit(1, true, true) end)
discard(function() spell(1, 0.1) end)
discard(function() spell(0, 2) end)
discard(function() emit("SPELL_MISSED",player,"Dummy",1,"Name",2,secret) end)
discard(function() emit("SPELL_MISSED",player,"Dummy",1,"Name",2,"UNKNOWN") end)
discard(function() for i=1,65 do emit("SPELL_MISSED",player,"Dummy",i,"Name",2,"MISS") end end)
discard(function() emit("SPELL_DAMAGE", player, "Dummy", 100, "Name", 2, 7) end)
discard(function() emit("SPELL_DAMAGE", player, "Dummy", 100, "Name", 2, 7,0,2,0,0,0,1) end)
discard(function() emit("SWING_DAMAGE", player, "Dummy", 1) end)
discard(function() emit("SWING_MISSED", player, "Dummy", "UNKNOWN", false) end)
discard(function() emit("SWING_MISSED", player, "Dummy", secret, false) end)
discard(function() emit("SPELL_DAMAGE", player, secret, 1, "Name", 1, 42) end)
discard(function() for i=1,65 do spell(i, 1) end end)
discard(function()
    function CombatLogGetCurrentEventInfo() error("restricted") end
    fire(log)
end)
begin()
for i=1,65 do emit("SPELL_CAST_SUCCESS",player,nil,i) end
for i=1,64 do spell(i, 1) end
spell(64, 2)
done(600)
assert(#rows == 2 and rows[2].ability_damage == 66 and rows[2].swings == 0 and rows[2].first_ms == 0)
assert(rows[2].cast_limit and rows[2].casts["64"].id==64 and not rows[2].casts["65"])
begin()
hit(5)
emit("SPELL_CAST_SUCCESS",player,nil,secret)
done(1)
assert(#rows==3 and not rows[3].casts and rows[3].swing_damage==5)
do
    local nBefore = #notices
    begin()
    emit("SPELL_CAST_SUCCESS", player, nil, 10)
    emit("SPELL_CAST_SUCCESS", "", nil, 991)
    emit("SPELL_CAST_SUCCESS", nil, nil, 992)
    emit("SPELL_CAST_SUCCESS", secret, nil, 993)
    emit("ENVIRONMENTAL_DAMAGE", "", player, "Fire", 5)
    emit("SPELL_DAMAGE", "", "Dummy", 100, "Campfire", 4, 5, 0, 4, 0, 0, 0, false)
    emit("SPELL_DAMAGE", nil, "Dummy", 100, "Trap", 4, 5, 0, 4, 0, 0, 0, false)
    emit("SWING_MISSED", secret, "Dummy", "MISS", false)
    emit("SPELL_DAMAGE", secret, "Dummy", 100, "Name", 2, 99, 0, 2, 0, 0, 0, false)
    emit(secret, "Other", "Dummy", 1)
    local function emitRaw(...)
        local args, n = {...}, select("#", ...)
        function CombatLogGetCurrentEventInfo() return unpack(args, 1, n) end
        fire(log)
    end
    emitRaw(clock, "SPELL_CAST_SUCCESS", false, player, secret, 1, 0, nil, secret, 2, 0, 11)
    emitRaw(clock, "SPELL_DAMAGE", false, player, secret, 1, 0, "Dummy", secret, 2, 0, 100, secret, 2, 25, secret, 2, secret, secret, secret, true)
    emitRaw(clock, "SWING_DAMAGE", false, player, secret, 1, 0, "Dummy", secret, 2, 0, 30, secret, 1, secret, secret, secret, false, false, secret, false)
    done(1)
    assert(#notices == nBefore and #rows == 4 and rows[4].ability_damage == 25 and rows[4].swing_damage == 30 and rows[4].targets == 1)
    assert(rows[4].casts["1"].id == 10 and rows[4].casts["2"].id == 11 and not rows[4].casts["3"])
end
discard(function() emit(secret, player, "Dummy", 1) end)
begin()
hit(5)
local stale = frame.fn
stop()
assert(not frame.fn and not next(frame.events))
stale(frame, finish)
assert(#rows == 4)
