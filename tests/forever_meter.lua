-- Appended to the real packaged menu test. No external combat log or player data.
local meter=assert(buttons[13])
assert(meter.text=="Record fights")
meter:click()
assert(not AzerothOperatorMeterData and labels[3].text:find("Enable"))
assert(loadfile("Store.lua"))()
local meterFrame,clock,kind
function CreateFrame()
    meterFrame=widget()
    return meterFrame
end
function GetTime() return clock end
function UnitGUID() return "Player-private" end
function UnitAttackPower() return 120,25,-5 end
function UnitAttackSpeed() return 2.4 end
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
    if kind=="SWING_DAMAGE" then return log(50,0,1,0,0,0,true,false,false,false) end
    return log(123,"Private spell",2,40)
end
meter:click()
assert(meterFrame and meter.text=="Stop fight recorder")
local function emit(event) meterFrame.scripts.OnEvent(meterFrame,event) end
for i=1,21 do
    clock=i*20; combat=true
    emit("PLAYER_REGEN_DISABLED")
    clock=clock+0.5; kind="SWING_DAMAGE"; emit("COMBAT_LOG_EVENT_UNFILTERED")
    kind="SPELL_DAMAGE"; emit("COMBAT_LOG_EVENT_UNFILTERED")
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
