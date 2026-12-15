-- Local Forever gear review. No SavedVariables input, slash handler or deferred equip.
local _, AO = ...
if AO.family ~= "forever" then return end

local targets = {
    HEAD={1}, NECK={2}, SHOULDER={3}, CHEST={5}, ROBE={5}, WAIST={6}, LEGS={7},
    FEET={8}, WRIST={9}, HAND={10}, FINGER={11,12}, TRINKET={13,14}, CLOAK={15},
    WEAPONMAINHAND={16}, WEAPON={16}, ["2HWEAPON"]={16}, WEAPONOFFHAND={17},
    SHIELD={17}, HOLDABLE={17}, RANGED={18}, RANGEDRIGHT={18}, THROWN={18}, RELIC={18}
}
local names = {"Head","Neck","Shoulders","","Chest","Waist","Legs","Feet","Wrists","Hands",
    "Ring 1","Ring 2","Trinket 1","Trinket 2","Back","Main hand","Off hand","Ranged"}
local goals = {"Balanced","Melee","Caster","Survival"}
local weights = {
    {STRENGTH=10,AGILITY=10,STAMINA=10,INTELLECT=10,SPIRIT=10,DAMAGE_PER_SECOND=10,ARMOUR=1},
    {STRENGTH=10,AGILITY=8,STAMINA=3,ATTACK_POWER=5,DAMAGE_PER_SECOND=55},
    {INTELLECT=10,SPIRIT=6,STAMINA=3},
    {STAMINA=15,HEALTH=1,ARMOUR=1}
}
local function score(item, goal)
    if not item then return 0 end
    if not item.native_stats then return end
    local sum = 0
    for key, value in pairs(item.native_stats) do
        local stat = key=="RESISTANCE0_NAME" and "ARMOUR" or key:match("^ITEM_MOD_(.+)_SHORT$")
        sum = sum + (weights[goal][stat] or 0)*value
    end
    return sum
end

local function identity()
    local _,build,_,interface=GetBuildInfo()
    local player=UnitGUID("player")
    assert(AO.family=="forever" and AO.variant=="live" and AO.interface==16001 and interface==AO.interface)
    assert(type(player)=="string" and player~="" and build and not InCombatLockdown())
    return player.."/"..build
end

local function completeBags(bags)
    local last=NUM_TOTAL_EQUIPPED_BAG_SLOTS or NUM_BAG_SLOTS
    if not last or last<4 or last>5 then return false end
    for bag=0,last do
        local occupied=0
        for _ in pairs(bags[tostring(bag)]) do occupied=occupied+1 end
        local capacity=C_Container.GetContainerNumSlots(bag)
        if bag==0 and capacity<1 then return false end
        if capacity>0 and C_Container.GetContainerNumFreeSlots(bag)~=capacity-occupied then return false end
        if capacity==0 and occupied~=0 then return false end
    end
    return true
end

local function scan(goal)
    local who, level=identity(), UnitLevel("player")
    local worn, bags=AO.collectors.equipment(), AO.collectors.bags()
    local complete=completeBags(bags)
    local counts, list, skipped={}, {}, 0
    local function count(item)
        counts[item.item_id]=(counts[item.item_id] or 0)+1
    end
    for _,item in pairs(worn) do count(item) end
    for _,bag in pairs(bags) do for _,item in pairs(bag) do count(item) end end
    for bag,slots in pairs(bags) do
        for pos,item in pairs(slots) do
            local kind=(item.equip_location or ""):match("^INVTYPE_(.+)$")
            local points=score(item,goal)
            if targets[kind] and item.count==1 and item.required_level and item.required_level<=level and points then
                for _,slot in ipairs(targets[kind]) do
                    local old=worn[tostring(slot)]
                    local before=score(old,goal)
                    local main=worn["16"] and worn["16"].equip_location
                    local hands=(slot==16 and worn["17"]) or (slot==17 and
                        (main~="INVTYPE_WEAPON" and main~="INVTYPE_WEAPONMAINHAND"))
                    if hands or not before then
                        skipped=skipped+1
                    elseif points>before and not (old and old.item_id==item.item_id) then
                        local paired=({[11]="12",[12]="11",[13]="14",[14]="13"})[slot]
                        if not paired or not worn[paired] or worn[paired].item_id~=item.item_id then
                            list[#list+1]={who=who,level=level,goal=goal,bag=tonumber(bag),pos=tonumber(pos),slot=slot,
                                item=item,old=old,main=slot==17 and worn["16"] or nil,before=before,points=points,gain=points-before,
                                single=complete and counts[item.item_id]==1}
                        end
                    end
                end
            elseif not kind or targets[kind] then skipped=skipped+1 end
        end
    end
    table.sort(list,function(a,b)
        if a.gain~=b.gain then return a.gain>b.gain end
        if a.slot~=b.slot then return a.slot<b.slot end
        if a.bag~=b.bag then return a.bag<b.bag end
        return a.pos<b.pos
    end)
    assert(identity()==who)
    return list,skipped
end

local function otherHand(op)
    if op.slot~=16 and op.slot~=17 then return true end
    local slot=33-op.slot
    local location=ItemLocation:CreateFromEquipmentSlot(slot)
    if IsInventoryItemLocked(slot) then return false end
    if op.slot==16 then
        return C_Item.DoesItemExist(location)==false and not C_Item.GetItemGUID(location)
            and not GetInventoryItemID("player",slot) and not GetInventoryItemLink("player",slot)
    end
    return op.main and op.main.guid and C_Item.DoesItemExist(location)==true
        and C_Item.GetItemGUID(location)==op.main.guid and GetInventoryItemID("player",slot)==op.main.item_id
        and GetInventoryItemLink("player",slot)==op.main.link
end

local function eligible(op)
    local i,old=op.item,op.old
    if not op.single or not i.guid or (old and not old.guid) then return "Check duplicate or unidentified item manually." end
    if not C_Item.EquipItemByName or not C_Item.IsBound or not C_Item.GetItemCount or not C_Item.DoesItemExist then return "Native equip checks unavailable." end
    local target=ItemLocation:CreateFromEquipmentSlot(op.slot)
    if not otherHand(op) or op.level~=UnitLevel("player") or C_Item.GetItemCount(i.item_id,false,false,false,false)~=1
        or C_Item.DoesItemExist(target)~=(old~=nil)
        or (not old and (C_Item.GetItemGUID(target) or GetInventoryItemLink("player",op.slot))) then
        return "Item count or destination unclear. Scan again."
    end
    local source=ItemLocation:CreateFromBagAndSlot(op.bag,op.pos)
    if C_Item.IsBound(source)~=true then return "Not confirmed bound. Review binding in the game." end
    if C_Item.GetItemGUID(source)~=i.guid or GetInventoryItemID("player",op.slot)~=(old and old.item_id)
        or (old and C_Item.GetItemGUID(ItemLocation:CreateFromEquipmentSlot(op.slot))~=old.guid)
        then return "Gear changed. Scan again." end
    local info=C_Container.GetContainerItemInfo(op.bag,op.pos)
    if not info or info.isLocked~=false or info.itemID~=i.item_id or info.stackCount~=1 or info.hyperlink~=i.link
        or IsInventoryItemLocked(op.slot) or GetCursorInfo() or UnitCastingInfo("player")
        or UnitChannelInfo("player") or UnitIsDeadOrGhost("player") or UnitAffectingCombat("player")
        then return "Finish the current action and scan again." end
end

local function same(a,b)
    if not a or not b then return a==b end
    return a.item_id==b.item_id and a.guid==b.guid and a.link==b.link and a.equip_location==b.equip_location
end

local function confirmed(op)
    if identity()~=op.who or not otherHand(op) or GetCursorInfo() then return false end
    local target=ItemLocation:CreateFromEquipmentSlot(op.slot)
    if IsInventoryItemLocked(op.slot) or C_Item.GetItemGUID(target)~=op.item.guid or GetInventoryItemID("player",op.slot)~=op.item.item_id then return false end
    local info=C_Container.GetContainerItemInfo(op.bag,op.pos)
    if not op.old then
        local source=ItemLocation:CreateFromBagAndSlot(op.bag,op.pos)
        return not info and C_Item.DoesItemExist(source)==false and not C_Item.GetItemGUID(source)
    end
    return info and info.itemID==op.old.item_id and info.isLocked==false
        and C_Item.GetItemGUID(ItemLocation:CreateFromBagAndSlot(op.bag,op.pos))==op.old.guid
end

function AO.GearPanel(panel,button,label)
    local goal,index,review,pending,serial=1,0,nil,nil,0
    local description=label(-290,"GameFontHighlightSmall","Scan bags for upgrades. Scores exclude effects and sets.")
    local apply,cycle,nextItem
    local function reset()
        review=nil
        index=0
        apply:SetEnabled(false)
        nextItem:SetEnabled(false)
        description:SetText(pending and "Scan to verify the last change. Do not repeat it."
            or "Scan bags for upgrades. Scores exclude effects and sets.")
    end
    local function inspect(advance)
        if pending then
            if not confirmed(pending) then return "Unconfirmed. Check bags and gear. Scan again or reload after manual review." end
            AO.lastGearReview.status="confirmed"
            local result="Equipped "..names[pending.slot]..". Scan for the next upgrade."
            pending=nil
            reset()
            return result
        end
        local requested=advance and index+1 or 1
        reset()
        local rows,skipped=scan(goal)
        if #rows==0 then return "No scored upgrade. Skipped checks: "..skipped.."." end
        index=(requested-1)%#rows+1
        local op=rows[index]
        nextItem:SetEnabled(#rows>1)
        local function title(item)
            if not item then return "Empty" end
            return (item.link:match("%[(.-)%]") or ("#"..item.item_id)):gsub("[|%c]"," "):sub(1,50)
        end
        description:SetText(("%d/%d  %s   +%.2f pts\n%s  >  %s\nBag %d, slot %d   /   Base stats only"):format(
            index,#rows,names[op.slot],op.gain,title(op.old),title(op.item),op.bag,op.pos))
        local reason=eligible(op)
        if reason then return reason end
        review=op
        apply:SetEnabled(true)
        return "Review the item and slot. Training and effects are unchecked."
    end
    local function equip()
        local op=review
        reset()
        if not op or pending then return "Scan bags before you equip." end
        local rows=scan(goal)
        local valid=false
        for _,r in ipairs(rows) do
            if op.who==r.who and op.level==r.level and op.goal==goal and op.bag==r.bag and op.pos==r.pos and op.slot==r.slot
                and op.points==r.points and op.before==r.before and same(op.item,r.item) and same(op.old,r.old) and same(op.main,r.main)
                and not eligible(r) then valid=true; break end
        end
        if not valid or identity()~=op.who or eligible(op) then return "Gear or player changed. Scan again." end
        serial=serial+1
        pending=op
        AO.lastGearReview={id=serial,status="outcome_unknown",slot=op.slot,item_id=op.item.item_id}
        description:SetText("Check bags and equipment. Scan to verify the change.")
        pcall(C_Item.EquipItemByName,op.item.item_id,op.slot)
        return inspect(false)
    end
    local scanButton=button(panel,-218,"Scan bags","Compare carried gear. After an equip request, check the result without another equip.",function() return inspect(false) end)
    cycle=button(panel,-218,"Balanced","Switch between Balanced, Melee, Caster and Survival. Scan again to compare.",function()
        if pending then return "Scan to check the last change first." end
        goal=goal%#goals+1
        cycle:SetText(goals[goal])
        reset()
        return goals[goal].." selected. Scan bags to compare."
    end)
    nextItem=button(panel,-252,"Next option","Review another independent swap. Recheck the goal and destination.",function() return inspect(true) end)
    apply=button(panel,-252,"Equip item","Request one swap for the reviewed, bound item. No automatic retries.",equip)
    for k,b in ipairs({scanButton,cycle,nextItem,apply}) do
        b:SetSize(142,28)
        b:ClearAllPoints()
        b:SetPoint("TOP",k%2==1 and -74 or 74,k<3 and -218 or -252)
    end
    panel:SetScript("OnHide",reset)
    reset()
end
