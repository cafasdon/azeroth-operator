-- Continue the packaged menu fixture with a separate, synthetic bag inventory.
local scan,goal,nextGear,apply=unpack(buttons,8)
assert(scan.text=="Scan bags" and goal.text=="Balanced" and not apply.enabled)
local actor,source,target,sourceGUID,targetGUID="A",600,500,"source","target"
local bound,duplicate,cursor,casting,swap,required=true,false,nil,nil,false,22
local effects=0
ItemLocation={
    CreateFromBagAndSlot=function(_,bag,pos) return "bag"..bag.."/"..pos end,
    CreateFromEquipmentSlot=function(_,slot) return "worn"..slot end,
}
function UnitGUID() return actor end
function GetCursorInfo() return cursor end
function UnitCastingInfo() return casting end
function UnitChannelInfo() end
function UnitIsDeadOrGhost() return false end
function UnitAffectingCombat() return combat end
local targetLock,hidden,level=false,false,22
function UnitLevel() return level end
function IsInventoryItemLocked() return targetLock end
C_Item.DoesItemExist=function(loc)
    if loc=="worn8" then return targetGUID~=nil end
    return sourceGUID~=nil
end
C_Item.GetItemCount=function() return duplicate and 2 or 1 end
C_Container.GetContainerNumFreeSlots=function()
    return 2-(source and 1 or 0)-((duplicate or hidden) and 1 or 0),0
end
function GetInventoryItemID(_,slot) if slot==8 then return target end end
function GetInventoryItemLink(_,slot) if slot==8 and target then return "item:"..target end end
C_Item.GetItemGUID=function(location)
    assert(C_Item.DoesItemExist(location), "Empty ItemLocation")
    if location=="worn8" then return targetGUID end
    if location=="bag0/1" then return sourceGUID end
    if location=="bag0/2" then return "second" end
end
C_Item.GetItemInfoInstant=function(link)
    return tonumber(link:match("item:(%d+)")),nil,nil,"INVTYPE_FEET"
end
C_Item.GetItemInfo=function() return "boot",nil,nil,nil,required end
C_Item.IsBound=function(location)
    assert(C_Item.DoesItemExist(location), "Empty ItemLocation")
    return bound
end
C_Item.GetItemStats=function(link)
    local new=link=="item:600"
    return {ITEM_MOD_STAMINA_SHORT=new and 4 or 2,RESISTANCE0_NAME=new and 16 or 12}
end
C_Container.GetContainerItemInfo=function(bag,pos)
    if source and bag==0 and (pos==1 or duplicate) then
        return {itemID=source,stackCount=1,isLocked=locked,hyperlink="item:"..source}
    end
end
local function complete()
    source,target=target,source
    sourceGUID,targetGUID=targetGUID,sourceGUID
end
C_Item.EquipItemByName=function(item,slot)
    assert(item==600 and slot==8 and AO.lastGearReview.status=="outcome_unknown")
    effects=effects+1
    if swap then complete() end
end
locked=false
do
    local rewards=assert(buttons[15])
    assert(rewards.text=="Quest rewards")
    local api,info=C_QuestLog,C_Item.GetItemInfo
    local oldCount,oldKind,oldChoice=GetNumQuestLogChoices,GetQuestLogChoiceInfoLootType,GetQuestLogChoiceInfo
    local selected=126
    C_QuestLog={GetSelectedQuest=function() return selected end,ShouldShowQuestRewards=function() return true end}
    GetNumQuestLogChoices=function() return 2 end
    GetQuestLogChoiceInfoLootType=function() return 0 end
    GetQuestLogChoiceInfo=function(i) return nil,nil,1,nil,nil,602-i end
    C_Item.GetItemInfo=function(key)
        if key==600 then return "Boots","item:600" end
        if key==601 then return nil end
        return info(key)
    end
    C_QuestLog.IsFailed=function(id) return id==126 end
    rewards:click()
    assert(labels[3].text:find("Quest failed",1,true) and not labels[5].text:find("Boots",1,true))
    C_QuestLog.IsFailed=nil
    rewards:click()
    assert(labels[5].text:find("Feet  +24.00 pts",1,true),labels[5].text.." "..labels[3].text)
    assert(labels[5].text:find("Choice 2: Boots",1,true))
    rewards:click()
    assert(labels[5].text:find("No comparison",1,true))
    required=23
    rewards:click()
    rewards:click()
    assert(labels[5].text:find("Requires level 23",1,true))
    required=22
    target=nil -- Still occupied according to ItemLocation.
    rewards:click()
    assert(labels[3].text:find("0 scored",1,true),labels[3].text)
    target=500
    local originalInfo=C_Item.GetItemInfo
    C_Item.GetItemInfo=function(key)
        if key==601 then return "Other","item:601" end
        return originalInfo(key)
    end
    rewards:click()
    assert(labels[3].text:find("2 scored",1,true) and labels[5].text:find("Choice 2: Boots",1,true))
    local originalChoice=GetQuestLogChoiceInfo
    GetQuestLogChoiceInfo=function(i) return nil,nil,1,nil,i==1,602-i end
    rewards:click()
    assert(labels[3].text:find("1 scored",1,true) and labels[5].text:find("Choice 1: Other",1,true))
    rewards:click()
    assert(labels[5].text:find("Cannot use this reward",1,true))
    local oldQuests,oldStats=AO.collectors.quests,C_Item.GetItemStats
    AO.collectors.quests=function()
        return {["126"]={title="Test",level=22,item_choices={
            ["1"]={item_id=601,quantity=1},["2"]={item_id=600,quantity=1}}}}
    end
    C_Item.GetItemStats=function(link)
        return {ITEM_MOD_MANA_REGENERATION_SHORT=link=="item:601" and 1.5 or 0,
                ITEM_MOD_INTELLECT_SHORT=link=="item:600" and 5 or 1,
                ITEM_MOD_SPELL_POWER_SHORT=link=="item:601" and 8 or 0}
    end
    local exported
    AO.RewardSnapshot({sections={quests=AO.collectors.quests()}},function(data)
        exported=data.choices
        return ""
    end,tostring)
    assert(exported["1"].id==601 and not exported["2"])
    GetQuestLogChoiceInfo=originalChoice
    AzerothOperatorRewardsReady=true
    manual:click()
    assert(AzerothOperatorRewardsData,labels[3].text)
    local function writeReward(file,key,value)
        local handle=assert(io.open(file,"wb"))
        handle:write(key..' = "'..value..'"\n')
        handle:close()
    end
    writeReward("reward-export.lua","AzerothOperatorExport",AzerothOperatorExport)
    writeReward("AzerothOperatorRewards.lua","AzerothOperatorRewardsData",AzerothOperatorRewardsData)
    selected=nil
    manual:click()
    assert(not AzerothOperatorRewardsData)
    AzerothOperatorRewardsReady=nil
    AO.collectors.quests,C_Item.GetItemStats=oldQuests,oldStats
    rewards:click()
    assert(labels[3].text:find("Select a quest") and not apply.enabled and effects==0)
    selected=126
    rewards:click()
    assert(labels[5].text:find("Choice 2: Boots",1,true))
    -- A copy already worn in either slot must not score against the empty partner.
    local oldID,oldLink=GetInventoryItemID,GetInventoryItemLink
    local exists,instant=C_Item.DoesItemExist,C_Item.GetItemInfoInstant
    for slot=11,14 do
        local kind=slot<13 and "FINGER" or "TRINKET"
        C_Item.GetItemInfoInstant=function(link)
            return tonumber(link:match("item:(%d+)")),nil,nil,"INVTYPE_"..kind
        end
        C_Item.DoesItemExist=function(loc) return loc=="worn"..slot end
        GetInventoryItemID=function(_,s) if s==slot then return 600 end end
        GetInventoryItemLink=function(_,s) if s==slot then return "item:600" end end
        rewards:click()
        assert(labels[3].text:find("1 scored",1,true),labels[3].text)
        assert(labels[5].text:find("Choice 1: Other",1,true),labels[5].text)
        rewards:click()
        assert(labels[5].text:find("Already equipped",1,true),labels[5].text)
    end
    GetInventoryItemID,GetInventoryItemLink=oldID,oldLink
    C_Item.DoesItemExist,C_Item.GetItemInfoInstant=exists,instant
    C_QuestLog,C_Item.GetItemInfo=api,info
    GetNumQuestLogChoices,GetQuestLogChoiceInfoLootType,GetQuestLogChoiceInfo=oldCount,oldKind,oldChoice
end
do
    panel:Show()
    local match=assert(buttons[14])
    assert(match.text=="Match plan" and planInput)
    local originalExists,originalGUID=C_Item.DoesItemExist,C_Item.GetItemGUID
    local originalEquip,originalInfo=C_Item.EquipItemByName,C_Container.GetContainerItemInfo
    local originalStats,originalInstant=C_Item.GetItemStats,C_Item.GetItemInfoInstant
    local originalFree=C_Container.GetContainerNumFreeSlots
    local helmet=false
    C_Item.DoesItemExist=function(loc)
        if loc=="worn1" then return helmet end
        if loc=="bag0/2" then return not helmet end
        return loc=="worn8" or loc=="bag0/1"
    end
    C_Item.GetItemGUID=function(loc)
        assert(C_Item.DoesItemExist(loc), "Empty ItemLocation")
        if loc=="worn1" or loc=="bag0/2" then
            if loc=="worn1" and helmet or loc=="bag0/2" and not helmet then return "helm" end
            return
        end
        return originalGUID(loc)
    end
    local oldID,oldLink=GetInventoryItemID,GetInventoryItemLink
    function GetInventoryItemID(unit,slot)
        if slot==1 and helmet then return 601 end
        return oldID(unit,slot)
    end
    function GetInventoryItemLink(unit,slot)
        if slot==1 and helmet then return "item:601" end
        return oldLink(unit,slot)
    end
    C_Container.GetContainerItemInfo=function(bag,pos)
        if bag==0 and pos==2 and not helmet then
            return {itemID=601,stackCount=1,isLocked=false,hyperlink="item:601"}
        end
        return originalInfo(bag,pos)
    end
    C_Container.GetContainerNumFreeSlots=function() return helmet and 1 or 0,0 end
    C_Item.GetItemInfoInstant=function(link)
        if link=="item:601" then return 601,nil,nil,"INVTYPE_HEAD" end
        return originalInstant(link)
    end
    C_Item.GetItemStats=function() return {ITEM_MOD_STAMINA_SHORT=1} end
    local swaps,delayed=0,true
    C_Item.EquipItemByName=function(id,slot)
        swaps=swaps+1
        if delayed then return end
        if id==600 and slot==8 then complete()
        elseif id==601 and slot==1 then helmet=true end
    end
    for _,bad in ipairs({"",arg[1].."-",arg[1].."X","AZ1-1234",arg[1]:rep(6)}) do
        planInput:SetText(bad);match:click();assert(not apply.enabled)
    end
    -- A valid first step must not authorise a broken tail.
    planInput:SetText(arg[1]:sub(1,21).."0000000000000000")
    match:click()
    assert(not apply.enabled and swaps==0 and labels[3].text:find("step 2",1,true),labels[3].text)
    planInput:SetText(arg[1])
    local originalBound=C_Item.IsBound
    C_Item.IsBound=function(loc)
        assert(C_Item.DoesItemExist(loc), "Empty ItemLocation")
        return loc~="bag0/2"
    end
    match:click()
    assert(not apply.enabled and swaps==0 and labels[3].text:find("Step 2 (Head)",1,true),labels[3].text)
    C_Item.IsBound=originalBound
    GameTooltip.IsOwned=function(self,button) return self.shown and button==match end
    match.scripts.OnEnter(match)
    assert(GameTooltip.hint:find("Paste",1,true))
    match:click()
    assert(GameTooltip.hint:find("1. Feet",1,true) and GameTooltip.hint:find("2. Head",1,true))
    match.scripts.OnLeave(match)
    GameTooltip.IsOwned=nil
    assert(labels[5].text:find("2 left",1,true))
    C_Item.IsBound=function(loc)
        assert(C_Item.DoesItemExist(loc), "Empty ItemLocation")
        return loc~="bag0/2"
    end
    apply:click()
    assert(not apply.enabled and swaps==0 and labels[3].text:find("Step 2",1,true))
    C_Item.IsBound=originalBound
    -- The same copies in different bag slots must not match the saved plan.
    local info,guid=C_Container.GetContainerItemInfo,C_Item.GetItemGUID
    C_Container.GetContainerItemInfo=function(bag,pos)
        return info(bag,bag==0 and (3-pos) or pos)
    end
    C_Item.GetItemGUID=function(loc)
        return guid(loc=="bag0/1" and "bag0/2" or loc=="bag0/2" and "bag0/1" or loc)
    end
    match:click();assert(not apply.enabled and swaps==0)
    C_Container.GetContainerItemInfo,C_Item.GetItemGUID=info,guid
    name="Other";match:click();assert(not apply.enabled);name="Synthetic"
    bound=false;match:click();assert(not apply.enabled);bound=true
    match:click();assert(apply.enabled and swaps==0,labels[3].text)
    targetGUID="changed";apply:click();assert(swaps==0 and not apply.enabled);targetGUID="target"
    match:click();planInput:SetText("");assert(not apply.enabled)
    planInput:SetText(arg[1]);match:click();apply:click()
    assert(swaps==1 and target==500 and not apply.enabled and planInput:GetText()==arg[1])
    tick();tick()
    assert(swaps==1 and AO.lastGearReview.status=="outcome_unknown" and not apply.enabled)
    delayed=false
    complete()
    tick()
    assert(swaps==1 and target==600 and not apply.enabled and #planInput:GetText()==20,labels[3].text)
    tick()
    assert(apply.enabled and swaps==1,labels[3].text);apply:click()
    assert(swaps==2 and helmet and planInput:GetText()=="" and not apply.enabled,labels[3].text)
    assert(labels[3].text=="Last swap confirmed. Check your gear.")
    complete()
    local kinds={"HEAD","NECK","SHOULDER","CHEST","WAIST","LEGS","FEET","WRIST","HAND",
        "FINGER","FINGER","TRINKET","TRINKET","CLOAK"}
    local expected={1,2,3,5,6,7,8,9,10,12,11,14,13,15}
    local worn,bag={[11]=800,[13]=801},{}
    local capacity=C_Container.GetContainerNumSlots
    for i=1,14 do bag[i]=700+i end
    local function at(loc)
        local slot=loc:match("^worn(%d+)$")
        if slot then return worn[tonumber(slot)] end
        return bag[tonumber(loc:match("^bag0/(%d+)$") or "0")]
    end
    C_Item.DoesItemExist=function(loc) return at(loc)~=nil end
    C_Item.GetItemGUID=function(loc)
        assert(C_Item.DoesItemExist(loc), "Empty ItemLocation")
        return "copy"..at(loc)
    end
    C_Item.GetItemInfoInstant=function(link)
        local n=tonumber(link:match("item:(%d+)"))
        return n,nil,nil,"INVTYPE_"..(n==800 and "FINGER" or n==801 and "TRINKET" or kinds[n-700])
    end
    C_Item.GetItemStats=function(link)
        local n=tonumber(link:match("item:(%d+)"))
        return {ITEM_MOD_STAMINA_SHORT=n>=800 and 1 or 40-2*(n-700)}
    end
    function GetInventoryItemID(_,slot) return worn[slot] end
    function GetInventoryItemLink(_,slot) return worn[slot] and "item:"..worn[slot] end
    C_Container.GetContainerNumSlots=function(b) return b==0 and 14 or 0 end
    C_Container.GetContainerNumFreeSlots=function(b)
        if b~=0 then return 0,0 end
        local free=14
        for _ in pairs(bag) do free=free-1 end
        return free,0
    end
    C_Container.GetContainerItemInfo=function(b,pos)
        local n=b==0 and bag[pos]
        if n then return {itemID=n,stackCount=1,isLocked=false,hyperlink="item:"..n} end
    end
    local calls=0
    C_Item.EquipItemByName=function(id,slot)
        calls=calls+1
        assert(id==bag[calls] and slot==expected[calls])
        if calls==14 then return end
        bag[calls],worn[slot]=worn[slot],id
    end
    planInput:SetText(arg[2].."-0123456789abcdef")
    match:click();assert(not apply.enabled)
    planInput:SetText(arg[2])
    match:click()
    match.scripts.OnEnter(match)
    assert(GameTooltip.hint:find("14. Back",1,true))
    match.scripts.OnLeave(match)
    local guidBefore=C_Item.GetItemGUID
    C_Item.GetItemGUID=function(loc)
        assert(C_Item.DoesItemExist(loc), "Empty ItemLocation")
        return loc=="bag0/14" and "changed" or guidBefore(loc)
    end
    apply:click()
    assert(calls==0 and not apply.enabled and labels[3].text:find("step 14",1,true),labels[3].text)
    C_Item.GetItemGUID=guidBefore
    match:click()
    for i=1,14 do
        if i==3 then
            panel:Hide();panel.scripts.OnHide();panel:Show();tick()
            assert(not apply.enabled);match:click()
        elseif i==4 then
            local text=planInput:GetText()
            planInput:SetText("");planInput:SetText(text);tick()
            assert(not apply.enabled);match:click()
        elseif i==5 then
            combat=true;tick();combat=false
            assert(not apply.enabled);match:click()
        elseif i==6 then
            bound=false;tick();bound=true
            assert(not apply.enabled);match:click()
        elseif i==7 then
            level=23;tick();level=22
            assert(not apply.enabled);match:click()
        elseif i==8 then
            match:click();tick()
        elseif i>1 then tick() end
        assert(apply.enabled and calls==i-1,labels[3].text)
        if i==10 then
            -- Same item ID and link, but a different copy in the other slot.
            local current=C_Item.GetItemGUID
            C_Item.GetItemGUID=function(loc)
                assert(C_Item.DoesItemExist(loc), "Empty ItemLocation")
                return loc=="worn11" and "other-copy" or current(loc)
            end
            apply:click();assert(not apply.enabled and calls==9)
            C_Item.GetItemGUID=current
            match:click();assert(apply.enabled)
            worn[11]=710
            apply:click();assert(not apply.enabled and calls==9)
            worn[11]=800
            match:click();assert(apply.enabled)
        end
        apply:click()
        if i==14 then
            for attempt=1,6 do tick() end
            assert(calls==14 and not apply.enabled and #timers==0 and AO.lastGearReview.status=="outcome_unknown")
            assert(#planInput:GetText()==20)
            bag[i],worn[expected[i]]=worn[expected[i]],bag[i]
            match:click()
        end
        assert(calls==i and worn[expected[i]]==700+i,labels[3].text)
    end
    assert(planInput:GetText()=="" and not apply.enabled)
    C_Container.GetContainerNumSlots=capacity
    C_Item.DoesItemExist,C_Item.GetItemGUID=originalExists,originalGUID
    C_Item.EquipItemByName,C_Container.GetContainerItemInfo=originalEquip,originalInfo
    C_Item.GetItemStats,C_Item.GetItemInfoInstant=originalStats,originalInstant
    C_Container.GetContainerNumFreeSlots=originalFree
    GetInventoryItemID,GetInventoryItemLink=oldID,oldLink
end
scan:click()
assert(apply.enabled and labels[5].text:find("+24.00",1,true),labels[3].text)
for i,points in ipairs({6,6,34,24}) do
    goal:click(); assert(not apply.enabled); scan:click()
    assert(labels[5].text:find("+"..points..".00",1,true))
end
for _,condition in ipairs({"bound","duplicate","cursor","casting","lock","actor","source","target","level"}) do
    scan:click(); assert(apply.enabled)
    if condition=="bound" then bound=false elseif condition=="duplicate" then duplicate=true
    elseif condition=="cursor" then cursor="item" elseif condition=="casting" then casting="spell"
    elseif condition=="lock" then locked=true elseif condition=="actor" then actor="B"
    elseif condition=="source" then sourceGUID="changed" elseif condition=="target" then targetGUID="changed"
    else required=23 end
    apply:click()
    assert(effects==0 and not apply.enabled,condition)
    actor,sourceGUID,targetGUID="A","source","target"
    bound,duplicate,cursor,casting,locked,required=true,false,nil,nil,false,22
end
do
    local savedExists=C_Item.DoesItemExist
    local calls=0
    scan:click(); assert(apply.enabled)
    C_Item.DoesItemExist=function(loc)
        if loc=="bag0/1" then calls=calls+1; return calls<=1 end
        return savedExists(loc)
    end
    apply:click()
    C_Item.DoesItemExist=savedExists
    assert(effects==0 and not apply.enabled and calls>=2 and labels[3].text:find("Gear or player changed",1,true),labels[3].text)
end
hidden=true; scan:click(); assert(not apply.enabled); hidden=false
target=nil; scan:click(); assert(not apply.enabled); target=500
local count=C_Item.GetItemCount
C_Item.GetItemCount=function() return 2 end
scan:click(); assert(not apply.enabled)
C_Item.GetItemCount=count
scan:click(); level=23; apply:click(); assert(effects==0); level=22
scan:click(); combat=true; apply:click(); combat=false
assert(effects==0)
panel.scripts.OnHide(); assert(not apply.enabled)
scan:click(); apply:click(); assert(effects==1 and not apply.enabled)
scan:click(); goal:click(); scan:click()
assert(effects==1 and AO.lastGearReview.status=="outcome_unknown" and not apply.enabled)
complete()
targetLock=true; scan:click(); assert(AO.lastGearReview.status=="outcome_unknown")
targetLock=false; level=23
scan:click(); assert(effects==1 and AO.lastGearReview.status=="confirmed")
scan:click(); assert(not apply.enabled and effects==1)
source,target,sourceGUID,targetGUID,swap=600,nil,"fresh",nil,false
scan:click(); assert(apply.enabled)
apply:click()
assert(effects==2 and AO.lastGearReview.status=="outcome_unknown" and not apply.enabled)
complete()
scan:click()
assert(effects==2 and AO.lastGearReview.status=="confirmed" and not apply.enabled)

-- No off-hand recommendation if the existing main hand cannot be identified.
source,target,sourceGUID,targetGUID=600,500,"shield","main"
function GetInventoryItemID(_,slot) if slot==16 then return target end end
function GetInventoryItemLink(_,slot) if slot==16 then return "item:500" end end
C_Item.GetItemInfoInstant=function(link)
    return tonumber(link:match("item:(%d+)")),nil,nil,link=="item:600" and "INVTYPE_SHIELD" or nil
end
scan:click()
assert(labels[3].text:find("No scored upgrade") and not apply.enabled and effects==2)
-- A destination that looks empty through item ID alone can still have an instance.
C_Item.GetItemInfoInstant=function(link)
    return tonumber(link:match("item:(%d+)")),nil,nil,link=="item:600" and "INVTYPE_2HWEAPON" or "INVTYPE_WEAPON"
end
local unseen=true
C_Item.DoesItemExist=function(loc)
    if loc=="worn17" then return unseen end
    return true
end
C_Item.GetItemGUID=function(loc)
    assert(C_Item.DoesItemExist(loc), "Empty ItemLocation")
    if loc=="worn16" then return "main" end
    if loc=="worn17" and unseen then return "unseen" end
    if loc=="bag0/1" then return "source" end
end
scan:click(); assert(not apply.enabled)
unseen=false; scan:click(); assert(apply.enabled)
unseen=true; apply:click(); assert(effects==2 and not apply.enabled)
