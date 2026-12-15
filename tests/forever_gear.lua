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
    if location=="worn8" then return targetGUID end
    if location=="bag0/1" then return sourceGUID end
    if location=="bag0/2" then return "second" end
end
C_Item.GetItemInfoInstant=function(link)
    return tonumber(link:match("item:(%d+)")),nil,nil,"INVTYPE_FEET"
end
C_Item.GetItemInfo=function() return "boot",nil,nil,nil,required end
C_Item.IsBound=function() return bound end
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
source,target,sourceGUID,targetGUID,swap=600,nil,"fresh",nil,true
scan:click(); assert(apply.enabled)
apply:click()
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
    if loc=="worn16" then return "main" end
    if loc=="worn17" and unseen then return "unseen" end
    if loc=="bag0/1" then return "source" end
end
scan:click(); assert(not apply.enabled)
unseen=false; scan:click(); assert(apply.enabled)
unseen=true; apply:click(); assert(effects==2 and not apply.enabled)
