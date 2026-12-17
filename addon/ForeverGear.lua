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

-- A pasted plan only filters local candidates. Never accept item IDs, slots or actions from it.
local function fold(text,a,b)
    for i=1,#text do
        local n=text:byte(i)
        a=(a*257+n)%2147483647
        b=(b*263+n)%2147483629
    end
    return a,b
end

local function mark(text,a,b)
    return ("%08x%08x"):format(fold(text,a or 17,b or 31))
end

local function instance(item)
    assert(item.guid and item.link)
    return mark(table.concat({item.item_id,item.guid,item.link},"\031"))
end

local function context(worn,level)
    local _,build=GetBuildInfo()
    local keys={mark(table.concat({UnitName("player"),GetRealmName(),build,level},"\031"))}
    for slot=1,19 do
        local item=worn[tostring(slot)]
        local location=ItemLocation:CreateFromEquipmentSlot(slot)
        assert(C_Item.DoesItemExist(location)==(item~=nil))
        keys[#keys+1]=item and instance(item) or "-"
    end
    return keys
end

local eligible
-- Each desktop checksum includes the gear expected after all preceding swaps.
-- Project only distinct slots and copies. Native checks use the live, unchanged
-- destination for each slot, and run again on every click.
local function matchPlan(rows,keys,body)
    local slots,copies,preview={},{},{}
    local first
    for part in body:gmatch("[^%-]+") do
        local step=#preview+1
        local a,b=fold(table.concat(keys,"/").."/",17,31)
        local op
        for _,row in ipairs(rows) do
            if mark(table.concat({row.slot,row.bag,row.pos,row.copy},"/"),a,b)==part then
                if op then return {},0,"Ambiguous plan at step "..step..". Compare again." end
                op=row
            end
        end
        if not op or slots[op.slot] or copies[op.copy] then
            return {},0,"No exact match at step "..step..". Refresh the desk and compare again."
        end
        local reason=eligible(op)
        if reason then return {},0,"Step "..step.." ("..names[op.slot].."): "..reason end
        slots[op.slot],copies[op.copy]=true,true
        keys[op.slot+1]=op.copy
        first=first or op
        local title=(op.item.link:match("%[(.-)%]") or ("#"..op.item.item_id)):gsub("[|%c]"," ")
        preview[step]=("%d. %s - %s (bag %d, slot %d)"):format(step,names[op.slot],title,op.bag,op.pos)
    end
    if not first then return {},0,"Copy the plan again." end
    first.preview=preview
    return {first},0
end

local function scan(goal,code)
    local who, level=identity(), UnitLevel("player")
    local worn, bags=AO.collectors.equipment(), AO.collectors.bags()
    local complete=completeBags(bags)
    local prefix=code and context(worn,level)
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
                    elseif (not code and points>before or code and slot<=15
                            and item.guid and item.link)
                            and not (old and old.item_id==item.item_id) then
                        local paired=({[11]="12",[12]="11",[13]="14",[14]="13"})[slot]
                        if not paired or not worn[paired] or worn[paired].item_id~=item.item_id then
                            list[#list+1]={who=who,level=level,goal=goal,bag=tonumber(bag),pos=tonumber(pos),slot=slot,
                                item=item,old=old,main=slot==17 and worn["16"] or nil,before=before,points=points,gain=points-before,
                                code=code,copy=code and instance(item),single=complete and counts[item.item_id]==1}
                        end
                    end
                end
            elseif not kind or targets[kind] then skipped=skipped+1 end
        end
    end
    if code then
        assert(identity()==who)
        return matchPlan(list,prefix,code)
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
        return C_Item.DoesItemExist(location)==false
            and not GetInventoryItemID("player",slot) and not GetInventoryItemLink("player",slot)
    end
    return op.main and op.main.guid and C_Item.DoesItemExist(location)==true
        and C_Item.GetItemGUID(location)==op.main.guid and GetInventoryItemID("player",slot)==op.main.item_id
        and GetInventoryItemLink("player",slot)==op.main.link
end

eligible=function(op)
    local i,old=op.item,op.old
    if not op.single or not i.guid or (old and not old.guid) then return "Check duplicate or unidentified item manually." end
    if not C_Item.EquipItemByName or not C_Item.IsBound or not C_Item.GetItemCount or not C_Item.DoesItemExist then return "Native equip checks unavailable." end
    local target=ItemLocation:CreateFromEquipmentSlot(op.slot)
    if not otherHand(op) or op.level~=UnitLevel("player") or C_Item.GetItemCount(i.item_id,false,false,false,false)~=1
        or C_Item.DoesItemExist(target)~=(old~=nil)
        or (not old and GetInventoryItemLink("player",op.slot)) then
        return "Item count or destination unclear. Scan again."
    end
    local source=ItemLocation:CreateFromBagAndSlot(op.bag,op.pos)
    if C_Item.DoesItemExist(source)~=true then return "Gear changed. Scan again." end
    if C_Item.IsBound(source)~=true then return "Not confirmed bound. Review binding in the game." end
    if C_Item.GetItemGUID(source)~=i.guid or GetInventoryItemID("player",op.slot)~=(old and old.item_id)
        or (old and (C_Item.DoesItemExist(target)~=true or C_Item.GetItemGUID(target)~=old.guid))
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
    if IsInventoryItemLocked(op.slot) or C_Item.DoesItemExist(target)~=true
        or C_Item.GetItemGUID(target)~=op.item.guid or GetInventoryItemID("player",op.slot)~=op.item.item_id then return false end
    local info=C_Container.GetContainerItemInfo(op.bag,op.pos)
    local source=ItemLocation:CreateFromBagAndSlot(op.bag,op.pos)
    if not op.old then
        return not info and C_Item.DoesItemExist(source)==false
    end
    return info and info.itemID==op.old.item_id and info.isLocked==false
        and C_Item.DoesItemExist(source)==true and C_Item.GetItemGUID(source)==op.old.guid
end

local function rewardScore(item,worn,goal)
    if item.unusable then return "Cannot use this reward. Check the tooltip." end
    local slots=targets[(item.equip_location or ""):sub(9)]
    if not slots or not item.required_level or not item.native_stats then return end
    if item.required_level>UnitLevel("player") then return "Requires level "..item.required_level end
    local best,destination
    for _,slot in ipairs(slots) do
        -- Hand combinations need a separate compatibility check.
        if slot==16 or slot==17 then return "Check hand compatibility in game." end
        local old=worn[tostring(slot)]
        local location=ItemLocation:CreateFromEquipmentSlot(slot)
        if C_Item.DoesItemExist(location)~=(old~=nil)
            or GetInventoryItemID("player",slot)~=(old and old.item_id)
            or GetInventoryItemLink("player",slot)~=(old and old.link) then return end
        -- Do not recommend a second copy against the empty ring or trinket slot.
        if old and old.item_id==item.item_id then return "Already equipped. Check the tooltip." end
        local current=score(old,goal)
        if not current then return end
        local gain=score(item,goal)-current
        if not best or gain>best then best,destination=gain,slot end
    end
    return ("%s  %+.2f pts"):format(names[destination],best),best
end

-- Kept separate from the shared export so older readers can still import it.
function AO.RewardSnapshot(snapshot,json,hex)
    local id,items=AO.SelectedGearChoices()
    if not id or #items==0 then return end
    local quest=snapshot.sections.quests[tostring(id)]
    if not quest or quest.failed or not quest.item_choices then return end
    local rows={}
    for _,item in ipairs(items) do
        local key=tostring(item.index)
        local saved=quest.item_choices[key]
        if not saved or saved.item_id~=item.item_id then return end
        if not item.unusable and item.required_level and item.equip_location and item.native_stats and item.name then
            local s=item.native_stats
            rows[key]={id=item.item_id,name=item.name,level=item.required_level,location=item.equip_location,
                intellect=s.ITEM_MOD_INTELLECT_SHORT or 0,mana=s.ITEM_MOD_MANA_SHORT or 0,
                power=s.ITEM_MOD_SPELL_POWER_SHORT or 0,damage=s.ITEM_MOD_SPELL_DAMAGE_DONE_SHORT or 0,
                mp5=s.ITEM_MOD_MANA_REGENERATION_SHORT or 0}
        end
    end
    if not next(rows) then return end
    local payload=json({quest=id,character=snapshot.character,client=snapshot.client,
        captured=snapshot.captured_at,choices=rows})
    if #payload<=32768 then return (payload:gsub(".",hex)) end
end

-- Read only carried stacks. Do not request item links or scan equipped gear.
function AO.CarriedCounts()
    local function public(value)
        assert(not issecretvalue or not issecretvalue(value))
        return value
    end
    local function integer(value,low,high)
        assert(type(public(value))=="number" and value>=low and value<=high and value%1==0)
        return value
    end
    local counts={}
    local last=integer(NUM_TOTAL_EQUIPPED_BAG_SLOTS or NUM_BAG_SLOTS,4,5)
    for bag=0,last do
        local size=integer(C_Container.GetContainerNumSlots(bag),bag==0 and 1 or 0,512)
        local occupied=0
        for slot=1,size do
            local item=public(C_Container.GetContainerItemInfo(bag,slot))
            if item then
                assert(public(item.isLocked)==false)
                local id=integer(item.itemID,1,4294967295)
                counts[id]=(counts[id] or 0)+integer(item.stackCount,1,4294967295)
                occupied=occupied+1
            end
        end
        if size>0 then assert(integer(C_Container.GetContainerNumFreeSlots(bag),0,size)==size-occupied) end
    end
    return counts
end

local function recipeHelp(panel,button,y)
    local batches={1,5,10,20}
    local guide,previous,index
    local function plain(name,fallback)
        if (not issecretvalue or not issecretvalue(name)) and type(name)=="string"
            and #name>0 and #name<=128 and not name:find("[|%c]") then return name end
        return fallback
    end
    local function inspect(advance)
        local recipe=AO.collectors.selected_recipe()
        local id=recipe.recipe_id
        local title=plain(recipe.name,"Recipe #"..id)
        if not recipe.learned then return title,"Recipe not learned. Check the profession window for its source." end
        if recipe.requirements~="fixed_items" then return title,"Choose reagents in the profession window. No fixed shopping list." end
        local page=previous==id and index or 1
        if advance and previous==id then page=page%#batches+1 end
        local count=batches[page]
        local lines,rows={},{}
        local cd=recipe.cooldown
        if cd and cd.charges then lines[#lines+1]="Charges: "..cd.charges.."/"..cd.max_charges end
        if cd and (cd.remaining_seconds or 0)>0 then lines[#lines+1]="Cooldown: "..cd.remaining_seconds.." s" end
        for _,c in pairs(recipe.crafting_conditions or {}) do
            if not c.met then lines[#lines+1]="Missing: "..plain(c.name,c.kind) end
        end
        local before=AO.CarriedCounts()
        local stock=AO.CarriedCounts()
        local capacity
        for key,amount in pairs(recipe.reagents) do
            local item=tonumber(key)
            assert(before[item]==stock[item])
            local have,need=stock[item] or 0,amount*count
            capacity=math.min(capacity or math.huge,math.floor(have/amount))
            local ok,name=pcall(C_Item.GetItemInfo,item)
            rows[#rows+1]={id=item,name=plain(ok and name,"Item #"..key),have=have,need=need,left=math.max(0,need-have)}
        end
        table.sort(rows,function(a,b)
            if a.left==b.left then return a.id<b.id end
            return a.left>b.left
        end)
        lines[#lines+1]=capacity and ("Bag materials cover "..capacity.." crafts.") or "No fixed items required."
        for i=1,math.min(#rows,8) do
            local r=rows[i]
            lines[#lines+1]=r.name.." "..r.have.."/"..r.need..(r.left>0 and (" - need "..r.left) or " - enough")
        end
        if #rows>8 then lines[#lines+1]="Check "..(#rows-8).." more in the profession window." end
        lines[#lines+1]="Bags only. Check tools and availability. Click to change batch."
        lines[#lines+1]="Capture with this recipe open to plan supplies in Craft."
        local check=AO.collectors.selected_recipe()
        assert(check.recipe_id==id and check.learned and check.requirements=="fixed_items" and not InCombatLockdown())
        for k,v in pairs(recipe.reagents) do assert(check.reagents[k]==v) end
        for k,v in pairs(check.reagents) do assert(recipe.reagents[k]==v) end
        previous,index=id,page
        return title.." x "..count,table.concat(lines,"\n")
    end
    local function show(advance)
        if not GameTooltip then return "Recipe tooltip unavailable." end
        local title,body="Recipe help","Available outside combat."
        if not InCombatLockdown() then
            local ok,header,text=pcall(inspect,advance)
            if ok then title,body=header,text
            else
                previous=nil
                body="Open a local recipe and wait for bag changes to finish."
            end
        end
        GameTooltip:SetOwner(guide,"ANCHOR_RIGHT")
        GameTooltip:SetText(title)
        GameTooltip:AddLine(body,1,1,1,true)
        GameTooltip:Show()
        return "Recipe help: "..title
    end
    guide=button(panel,y,"Recipe help","Check materials for the open recipe.",function() return show(true) end)
    guide:SetScript("OnEnter",function() show(false) end)
    return guide
end

function AO.GearPanel(panel,button,label,feedback,layout)
    local goal,index,review,pending,serial=1,0,nil,nil,0
    local topY=layout and layout.topY or -218
    local descY=layout and layout.descY or -290
    local host=layout and layout.host or panel
    local rowStep=layout and 26 or 34
    local btnH=layout and 22 or 28
    local description=label(descY,"GameFontHighlightSmall","Scan bags for upgrades. Scores exclude effects and sets.")
    local apply,cycle,nextItem,input,refreshPreview
    local previousOrder,position
    local generation,follow=0,nil
    local function reset()
        generation=generation+1
        previousOrder=nil
        review=nil
        index=0
        apply:SetEnabled(false)
        nextItem:SetEnabled(false)
        if refreshPreview then pcall(refreshPreview) end
        description:SetText(pending and "Scan to verify the last change. Do not repeat it."
            or "Scan bags for upgrades. Scores exclude effects and sets.")
    end
    local function inspect(advance,code)
        if pending then
            if not confirmed(pending) then return "Unconfirmed. Check bags and gear. Scan again or reload after manual review." end
            AO.lastGearReview.status="confirmed"
            local result="Equipped "..names[pending.slot]..". Scan for the next upgrade."
            local op=pending
            pending=nil
            reset()
            if op.plan and input:GetText()==op.plan then
                local tail=op.plan:sub(22)
                input:SetText(tail~="" and "AZ1-"..tail or "")
                if tail=="" then return "Last swap confirmed. Check your gear." end
                if follow(op,0) then return "Swap confirmed. Checking the next item..." end
                return "Swap confirmed. Match plan for the next item."
            end
            return result
        end
        local requested=advance and index+1 or 1
        reset()
        local rows,skipped,reason=scan(goal,code)
        if reason then return reason end
        if code and #rows~=1 then return "No exact match. Refresh the desk and compare again." end
        if #rows==0 then return "No scored upgrade. Skipped checks: "..skipped.."." end
        index=(requested-1)%#rows+1
        local op=rows[index]
        nextItem:SetEnabled(#rows>1)
        local function title(item)
            if not item then return "Empty" end
            return (item.link:match("%[(.-)%]") or ("#"..item.item_id)):gsub("[|%c]"," "):sub(1,50)
        end
        if code then
            op.plan=input:GetText()
            description:SetText(("Plan match: %s  #%d\n%s > %s\nBag %d, slot %d  /  %d left"):format(
                names[op.slot],op.item.item_id,title(op.old):sub(1,17),title(op.item):sub(1,20),op.bag,op.pos,#op.preview))
        else
            description:SetText(("%d/%d  %s   +%.2f pts\n%s  >  %s\nBag %d, slot %d   /   Base stats only"):format(
            index,#rows,names[op.slot],op.gain,title(op.old),title(op.item),op.bag,op.pos))
        end
        reason=eligible(op)
        if reason then return reason end
        review=op
        apply:SetEnabled(true)
        if code then
            pcall(refreshPreview)
            return "Plan checked. Hover Match plan for the order. Review training and effects."
        end
        return "Review the item and slot. Training and effects are unchecked."
    end
    -- A timer can only check the previous request or preview one more item.
    -- An edit, a manual review or hiding the panel invalidates queued work.
    follow=function(op,tries)
        if not C_Timer or not C_Timer.After or not panel:IsShown() then return false end
        local token,text=generation,input:GetText()
        local function check()
            if generation~=token or input:GetText()~=text or not panel:IsShown() then return end
            if InCombatLockdown() or UnitAffectingCombat("player") then
                feedback:SetText("After combat, use Match plan to continue.")
                return
            end
            if tries>0 then
                if pending~=op then return end
                local result=inspect(false)
                if pending and tries>1 and follow(op,tries-1) then return end
                feedback:SetText(result)
            elseif not pending and identity()==op.who and UnitLevel("player")==op.level then
                feedback:SetText(inspect(false,text:sub(5)))
            else
                feedback:SetText("Player changed. Refresh the desk and compare again.")
            end
        end
        return pcall(C_Timer.After,0.5,function()
            if not pcall(check) then
                reset()
                feedback:SetText("Check your equipment. Use Match plan to continue.")
            end
        end)
    end
    local function equip()
        local op=review
        reset()
        if not op or pending then return "Scan bags before you equip." end
        if op.plan and input:GetText()~=op.plan then return "Match the plan again." end
        local rows,_,reason=scan(goal,op.code)
        if reason then return reason end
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
        local result=inspect(false)
        if pending and op.plan and input:GetText()==op.plan and follow(op,6) then
            return "Waiting for confirmation. No repeat equip request."
        end
        return result
    end
    local scanButton=button(panel,topY,"Scan bags","Compare carried gear. After an equip request, check the result without another equip.",function() return inspect(false) end)
    cycle=button(panel,topY,"Balanced","Switch between Balanced, Melee, Caster and Survival. Scan again to compare.",function()
        if pending then return "Scan to check the last change first." end
        goal=goal%#goals+1
        cycle:SetText(goals[goal])
        reset()
        return goals[goal].." selected. Scan bags to compare."
    end)
    nextItem=button(panel,topY-rowStep,"Next option","Review another independent swap. Recheck the goal and destination.",function() return inspect(true) end)
    apply=button(panel,topY-rowStep,"Equip item","Request one swap for the reviewed, bound item. No automatic retries.",equip)
    for k,b in ipairs({scanButton,cycle,nextItem,apply}) do
        b:SetSize(142,btnH)
        b:ClearAllPoints()
        b:SetPoint("TOP",host,"TOP",k%2==1 and -74 or 74,k<3 and topY or topY-rowStep)
    end
    if AO.NativeUI and AO.NativeUI.hook then AO.NativeUI.hook(panel,"OnHide",reset)
    else panel:SetScript("OnHide",reset) end
    reset()
    return function(y)
        local function rewards()
            local prior=previousOrder
            previousOrder=nil
            if pending then return "Scan to verify the last change first." end
            reset()
            local id,items,reason=AO.SelectedGearChoices()
            if reason=="failed" then return "Quest failed. Check the quest log for how to restart it." end
            if not id then return "Select a quest in the log. Wait for reward data, then try again." end
            if #items==0 then return "No item choices reported for this quest." end
            local worn=AO.collectors.equipment()
            local scored=0
            for _,candidate in ipairs(items) do
                candidate.result,candidate.gain=rewardScore(candidate,worn,goal)
                if candidate.gain then scored=scored+1 end
            end
            table.sort(items,function(a,b)
                if a.gain==b.gain then return a.index<b.index end
                return (a.gain or -math.huge)>(b.gain or -math.huge)
            end)
            local order={id,goal}
            for _,candidate in ipairs(items) do
                order[#order+1]=candidate.index.."/"..candidate.item_id.."/"..(candidate.result or "-")
            end
            local signature=table.concat(order,":")
            local i=prior==signature and position%#items+1 or 1
            local item=items[i]
            if C_QuestLog.GetSelectedQuest()~=id then return "Quest changed. Check again." end
            previousOrder,position=signature,i
            description:SetText(("%s  %d/%d  Quest #%d\nChoice %d: %s  #%d\n%s"):format(
                goals[goal],i,#items,id,item.index,(item.name or "Item"):gsub("[|%c]"," "):sub(1,25),
                item.item_id,item.result or "No comparison. Check the tooltip."))
            return scored.." scored, highest first. Base stats only. Check usability. Click again for next."
        end
        input=CreateFrame("EditBox",nil,host,"InputBoxTemplate")
        input:SetSize(132,btnH-2)
        input:SetPoint("TOP",host,"TOP",-72,y-1)
        input:SetAutoFocus(false)
        input:SetMaxLetters(256)
        input:SetScript("OnTextChanged",reset)
        input:SetScript("OnEscapePressed",function(self) self:ClearFocus() end)
        if AO.NativeUI and AO.NativeUI.placeholder then AO.NativeUI.placeholder(input,"Paste gear plan...") end
        local match=button(panel,y,"Match plan","Check all remaining gear swaps.",function()
            input:ClearFocus()
            if pending then return inspect(false) end
            reset()
            local text=input:GetText()
            local body=text:match("^AZ1%-([0-9a-f%-]+)$")
            if not body or #body>237 then return "Paste a gear plan from Gear or Sim." end
            for part in (body.."-"):gmatch("([^%-]*)%-") do
                if #part~=16 then return "Invalid plan. Copy it again." end
            end
            return inspect(false,body)
        end)
        local function showPreview(self)
            if not GameTooltip then return end
            GameTooltip:SetOwner(self,"ANCHOR_RIGHT")
            GameTooltip:SetText("Match plan",1,0.82,0)
            if review and review.preview and not InCombatLockdown() then
                GameTooltip:AddLine("Last check only. Equip item requests one change.",1,0.82,0,true)
                GameTooltip:AddLine(table.concat(review.preview,"\n"),1,1,1,true)
            else
                GameTooltip:AddLine("Paste the desk code on the left. Check every remaining swap before you equip.",1,1,1,true)
            end
            GameTooltip:Show()
        end
        match:SetScript("OnEnter",showPreview)
        refreshPreview=function()
            if GameTooltip and GameTooltip.IsOwned and GameTooltip:IsOwned(match) then showPreview(match) end
        end
        match:SetSize(142,btnH)
        match:ClearAllPoints()
        match:SetPoint("TOP",host,"TOP",74,y)
        local reward=button(panel,y-rowStep,"Quest rewards","Select a quest in the log. Click to cycle item choices against equipped gear. Uses cached base stats and the selected goal. No reward is claimed.",rewards)
        for i,b in ipairs({reward,recipeHelp(panel,button,y-rowStep)}) do
            b:SetSize(142,btnH)
            b:ClearAllPoints()
            b:SetPoint("TOP",host,"TOP",i==1 and -74 or 74,y-rowStep)
        end
    end
end
