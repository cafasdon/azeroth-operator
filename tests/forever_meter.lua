-- Appended to the real packaged menu test. No external combat log or player data.
local meter=assert(buttons[13])
assert(meter.text=="Record fights")
meter:click()
assert(not AzerothOperatorMeterData and labels[3].text:find("Enable"))
assert(loadfile("Store.lua"))()
local meterFrame,clock,kind,spellID
function CreateFrame()
    meterFrame=widget()
    return meterFrame
end
function GetTime() return clock end
function UnitGUID() return "Player-private" end
function UnitAttackPower() return 120,25,-5 end
function UnitAttackSpeed() return 2.4 end
function GetSpellBonusDamage(school)
    if school==3 then return 17 end
    if school==4 then return 0 end
    error("Unavailable")
end
local entryMana=460
function UnitPowerType() return 0 end
function UnitPowerMax(_,kind) assert(kind==0);return 1200 end
function UnitPower(_,kind) assert(kind==0);return entryMana end
function issecretvalue(v) return v==1199 end
function GetCritChance() return 12.25 end
function GetInventoryItemID(_,slot) if slot==16 then return 701 end end
function GetInventoryItemLink(_,slot) if slot==16 then return "item:701" end end
C_Item.DoesItemExist=function(loc) return loc=="worn16" end
C_Item.GetItemGUID=function(loc) if loc=="worn16" then return "instance" end end
name="Synthetic"
level=22
function CombatLogGetCurrentEventInfo()
    local function log(...)
        return clock,kind,false,"Player-private","Private actor",0,0,"Target-private","Private target",0,0,...
    end
    if kind=="SPELL_MISSED" then return log(915,"Private spell",8,"RESIST") end
    if kind=="SWING_DAMAGE" then return log(50,0,1,0,0,0,true,false,false,false) end
    return log(spellID or 123,"Private spell",2,40,0,2,0,0,0,true)
end
local rank=1
AO.collectors.talents=function()
    assert(not combat)
    return {staged_changes_observed=false,observed_node_count=1,
        definition_allocation={definitions={["123"]={purchased_rank=rank}}}}
end
meter:click()
assert(meterFrame and meter.text=="Stop fight recorder")
local function emit(event) meterFrame.scripts.OnEvent(meterFrame,event) end
for i=1,21 do
    entryMana=({[17]=1199,[18]=1201,[19]=0,[20]=0.5})[i] or 460
    clock=i*20; combat=true
    emit("PLAYER_REGEN_DISABLED")
    clock=clock+0.5; kind="SWING_DAMAGE"; emit("COMBAT_LOG_EVENT_UNFILTERED")
    kind="SPELL_CAST_SUCCESS"; emit("COMBAT_LOG_EVENT_UNFILTERED")
    kind="SPELL_DAMAGE"; emit("COMBAT_LOG_EVENT_UNFILTERED")
    kind="SPELL_MISSED"; emit("COMBAT_LOG_EVENT_UNFILTERED")
    if i==18 then emit("PLAYER_TALENT_UPDATE") end
    if i==20 then rank=2 end
    clock=clock+9.5; combat=false
    emit("PLAYER_REGEN_ENABLED")
    assert(AzerothOperatorMeterData,meter.text)
end
assert(meter.text=="Stop fight recorder (20)")
local finished=AzerothOperatorMeterData
emit("PLAYER_REGEN_DISABLED")
emit("PLAYER_EQUIPMENT_CHANGED")
emit("PLAYER_REGEN_ENABLED")
assert(finished==AzerothOperatorMeterData)
meter:click()
assert(not meterFrame.scripts.OnEvent and AzerothOperatorExport==saved)
local file=assert(io.open("AzerothOperatorMeter.lua","wb"))
file:write('AzerothOperatorMeterData = "'..finished..'"\n')
file:close()

-- A detailed pull must displace old rows when the byte cap comes first.
meter:click()
for i=1,20 do
    local previous=AzerothOperatorMeterData
    clock=500+i*20; combat=true
    emit("PLAYER_REGEN_DISABLED")
    kind="SPELL_PERIODIC_DAMAGE"
    for n=1,64 do
        spellID=i*100+n
        emit("COMBAT_LOG_EVENT_UNFILTERED")
    end
    clock=clock+10; combat=false
    emit("PLAYER_REGEN_ENABLED")
    assert(#AzerothOperatorMeterData<=131072 and previous~=AzerothOperatorMeterData)
end
assert(meter.text~="Stop fight recorder (20)" and meter.text:match("recorder %(%d+%)"))
meter:click()
local heavy=assert(io.open("dense-meter.lua","wb"))
heavy:write('AzerothOperatorMeterData = "'..AzerothOperatorMeterData..'"')
heavy:close()
