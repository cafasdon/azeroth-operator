-- This optional local-only file is separate from the ordinary snapshot export.
local _, AO = ...
if AO.family~="forever" or AO.variant~="live" or AO.interface~=16001 then return end

local function profile()
    local _,build,_,interface=GetBuildInfo()
    assert(interface==AO.interface)
    local _,class=UnitClass("player")
    local _,race=UnitRace("player")
    local worn={}
    for slot=1,19 do
        local id=GetInventoryItemID("player",slot)
        local location=ItemLocation:CreateFromEquipmentSlot(slot)
        assert(C_Item.DoesItemExist(location)==(id~=nil))
        if id then
            worn[tostring(slot)]={id=id,guid=assert(C_Item.GetItemGUID(location)),
                link=assert(GetInventoryItemLink("player",slot))}
        end
    end
    return {version=1,build=tostring(build),interface=interface,name=UnitName("player"),
        realm=GetRealmName(),class=class,race=race,level=UnitLevel("player"),worn=worn}
end

local function optional(fn,limit,multiplier)
    local ok,value=pcall(function()
        local n=fn()
        assert(not issecretvalue or not issecretvalue(n))
        assert(type(n)=="number" and n>=0 and n<=limit)
        return math.floor(n*multiplier+0.5)
    end)
    if ok then return value end
end

function AO.MeterPanel(panel,button,json,hex)
    local stop,startInfo,startKey,last,history,control
    local function context(phase)
        local token=json(profile())
        if phase=="start" then
            startKey=token
            startInfo={
                ap=optional(function()
                    local base,positive,negative=UnitAttackPower("player")
                    return base+positive+negative
                end,100000,1),
                speed_ms=optional(function() return UnitAttackSpeed("player") end,10,1000),
                crit_bp=optional(function() return GetCritChance() end,100,100)
            }
        end
        return token
    end
    local function publish(row)
        assert(not InCombatLockdown() and AzerothOperatorMeterReady==true)
        local current=profile()
        local key=json(current)
        assert(key==startKey)
        local nextRows={}
        if key==last then
            for i=math.max(1,#history-18),#history do nextRows[#nextRows+1]=history[i] end
        end
        row.start=startInfo
        row.finished=GetServerTime()
        nextRows[#nextRows+1]=row
        local map={}
        for i,fight in ipairs(nextRows) do map[tostring(i)]=fight end
        local payload=json({profile=current,fights=map})
        assert(#payload<=65536)
        AzerothOperatorMeterData=payload:gsub(".",hex)
        last,history=key,nextRows
        control:SetText("Stop fight recorder ("..#history..")")
    end
    local function notify()
        if stop then control:SetText("Stop recorder - fight skipped") end
    end
    control=button(panel,-432,"Record fights",
        "Opt in for this session. Keep up to 20 fights with the same gear locally. A new sample replaces older sessions. Reload or log out to save.",
        function()
            if stop then
                stop()
                stop=nil
                control:SetText("Record fights")
                return "Stopped. Reload or log out to save. Check Sim on the desktop."
            end
            if AzerothOperatorMeterReady~=true then return "Enable Azeroth Operator Meter and restart the game." end
            assert(not UnitAffectingCombat("player"))
            profile()
            stop=AO.NewFightObserver(context,publish,notify)
            control:SetText("Stop fight recorder")
            return "Recording your next fights. Capture your gear before you log out."
        end)
end
