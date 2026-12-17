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

-- Both readings are optional. Never store a partial or restricted resource pair.
local function readMana()
    local function checked(n)
        assert(not issecretvalue or not issecretvalue(n))
        assert(type(n)=="number" and n>=0 and n<=100000 and n%1==0)
        return n
    end
    assert(checked(UnitPowerType("player"))==0)
    local maximum=checked(UnitPowerMax("player",0))
    local current=checked(UnitPower("player",0))
    assert(maximum>0 and current<=maximum)
    assert(checked(UnitPowerMax("player",0))==maximum and checked(UnitPowerType("player"))==0)
    return {current=current,maximum=maximum}
end

function AO.MeterPanel(panel,button,json,hex,forget,y)
    local stop,startInfo,startKey,last,history,control
    local ranks,before
    local function purchased()
        local t=AO.collectors.talents()
        assert(t.staged_changes_observed==false)
        local out,count={},0
        for id,node in pairs(t.definition_allocation.definitions) do
            local n=node.purchased_rank
            assert(type(id)=="string" and id:match("^[1-9]%d*$") and tonumber(id)<=2147483647)
            assert(n>=0 and n<=9 and n%1==0)
            out[id],count=n,count+1
        end
        assert(count==t.observed_node_count and count>0 and count<=128)
        return out
    end
    -- The Forever collector only runs outside combat.
    local function refreshRanks()
        local ok,current=pcall(purchased)
        before=ok and current or nil
    end
    local function context(phase)
        if phase=="talents" then
            ranks,before=nil,nil
            if not InCombatLockdown() then refreshRanks() end
            return
        end
        local token=json(profile())
        if phase=="start" then
            ranks=before
            startKey=token
            -- GetSpellBonusDamage uses school indices, the desk uses school masks.
            local power={}
            for school=2,7 do
                local value=optional(function() return GetSpellBonusDamage(school) end,100000,1)
                if value then power[string.format("%d",2^(school-1))]=value end
            end
            local ok,mana=pcall(readMana)
            startInfo={
                mana=ok and mana or nil,
                power=next(power) and power or nil,
                ap=optional(function()
                    local base,positive,negative=UnitAttackPower("player")
                    return base+positive+negative
                end,100000,1),
                speed_ms=optional(function() return UnitAttackSpeed("player") end,10,1000),
                crit_bp=optional(function() return GetCritChance() end,100,100)
            }
        end
        if phase=="end" then
            refreshRanks()
            if not before or not ranks or json(before)~=json(ranks) then ranks=nil end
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
        row.talent_ranks=ranks
        row.start=startInfo
        row.finished=GetServerTime()
        nextRows[#nextRows+1]=row
        -- Detailed fights can fill the store before the 20-fight limit.
        local payload
        repeat
            local map={}
            for i,fight in ipairs(nextRows) do map[tostring(i)]=fight end
            payload=json({profile=current,fights=map})
            if #payload>65536 then
                assert(#nextRows>1)
                table.remove(nextRows,1)
            end
        until #payload<=65536
        AzerothOperatorMeterData=payload:gsub(".",hex)
        last,history=key,nextRows
        control:SetText("Stop fight recorder ("..#history..")")
    end
    local function notify()
        if stop then control:SetText("Stop recorder - fight skipped") end
    end
    local function startRecording()
        assert(AzerothOperatorMeterReady==true and not stop and not UnitAffectingCombat("player"))
        profile()
        refreshRanks()
        stop=AO.NewFightObserver(context,publish,notify)
        control:SetText("Stop fight recorder")
    end
    local function stopRecording(manual)
        if manual and forget then forget() end
        if stop then stop() end
        stop=nil
        control:SetText("Record fights")
    end
    control=button(panel,y or -466,"Record fights",
        "Remember enables auto-start. Stop clears it for fights. Save damage, spell failures and the first 64 player spell successes per fight locally, up to 20 fights with the same gear. A new sample replaces older sessions. Reload or log out to save.",
        function()
            if stop then
                stopRecording(true)
                return "Stopped. Reload or log out to save. Check Sim on the desktop."
            end
            if AzerothOperatorMeterReady~=true then return "Enable Azeroth Operator Meter and restart the game." end
            startRecording()
            return "Recording your next fights. Capture your gear before you log out."
        end)
    return {active=function() return stop~=nil end, start=startRecording, stop=stopRecording}
end
