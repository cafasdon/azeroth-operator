-- Ordered desktop routes live only in the menu. No SavedVariables or commands.
local _, AO = ...
if AO.family~="forever" or AO.variant~="live" or AO.interface~=16001 then return end

local function questKeys(keys,named)
    local checks,seen={},{}
    for token in (keys.."+"):gmatch("([^+]*)%+") do
        local tag,id,n=token:match("^([IMO])([1-9]%d*):([1-9]%d?)$")
        local goal
        if not tag and named then
            tag,id,n,goal=token:match("^([IMO])([1-9]%d*):([1-9]%d?):([1-9]%d*)$")
            if not goal or #goal>7 or tonumber(n)<2 then return end
        end
        if not tag then
            id=token:match("^T([1-9]%d*)$")
            tag="T"
        end
        if not id or #id>10 or tonumber(id)>4294967295 or (n and tonumber(n)>64)
            or #checks>=32 then return end
        local key=tag..id..":"..(goal or "")
        if seen[key] then return end
        seen[key]=true
        checks[#checks+1]={id=tonumber(id),count=tonumber(n),goal=tonumber(goal),
            kind=tag=="I" and "item" or tag=="M" and "monster" or tag=="O" and "object" or nil}
    end
    return checks
end

local function stockKeys(keys,seen,limit)
    local checks={}
    for token in (keys.."+"):gmatch("([^+]*)%+") do
        local tag,id,n=token:match("^([BH])([1-9]%d*):([1-9]%d*)$")
        if not id or #id>10 or tonumber(id)>4294967295 or #n>7 or (tag=="H" and n~="1")
            or seen[id] or (seen.mode and seen.mode~=tag) or #checks>=(limit or 32) then return end
        seen[id],seen.mode=true,tag
        checks[#checks+1]={id=tonumber(id),count=tonumber(n),kind=tag=="B" and "supply" or "hunt"}
    end
    return checks
end

function AO.ParseRouteBook(text)
    if type(text)~="string" or #text>8192 then return end
    if text:sub(1,4)=="AC1;" then
        local n,keys=text:match("^AC1;([1-9]%d?%d?);([B%d:+]+);END$")
        local checks=keys and stockKeys(keys,{},256)
        if checks and #checks==tonumber(n) then
            return {{stock=true,checklist=true,label="Bag checklist",checks=checks}}
        end
        return
    end
    local version,count,pos=text:match("^AR([1234]);([1-9]%d?);()")
    if version=="1" and #text>6000 then return end
    count=tonumber(count)
    if not count or count>64 then return end
    local rows,turnIn,expected={},nil,{}
    for i=1,count do
        local stop=text:find(";",pos,true)
        if not stop or stop-pos>752 then return end
        local map,x,y,label=text:sub(pos,stop-1):match("^(%d+),(%d+),(%d+),(.+)$")
        if not map or #map>6 or #x>5 or #y>5 then return end
        local checks
        if version=="3" then
            local keys
            keys,label=label:match("^([^,]+),(.+)$")
            checks=keys and stockKeys(keys,expected)
            if not checks or #checks==0 then return end
        elseif version=="2" or version=="4" then
            local keys
            keys,label=label:match("^([^,]+),(.+)$")
            checks=keys and questKeys(keys,version=="4")
            if not checks or #checks==0 then return end
            for _,check in ipairs(checks) do
                if turnIn==nil then turnIn=not check.kind end
                if turnIn~=(not check.kind) then return end
                local key=(check.kind or "turn")..check.id
                if expected[key] and expected[key]~=check.count then return end
                expected[key]=check.count
            end
        end
        if #label>60 or not label:match("^[A-Za-z0-9 ._#'():+/%-]+$") or not label:find("%S") then return end
        map,x,y=tonumber(map),tonumber(x),tonumber(y)
        if map<1 or x>10000 or y>10000 then return end
        rows[i]={map=map,x=x/10000,y=y/10000,label=label,checks=checks,stock=version=="3"}
        pos=stop+1
    end
    if text:sub(pos)=="END" then return rows end
end

-- Only named routes can distinguish counters by required quantity.
local function public(value)
    assert(not issecretvalue or not issecretvalue(value))
    return value
end

-- AT1 rank strings and two-digit steps use the packaged Forever tree order.
local function allowed(nodes,ranks,i)
    local node=nodes[i]
    if not node or ranks[i]>node.cap then return false end
    if node.parent and ranks[node.parent]~=nodes[node.parent].cap then return false end
    local earlier=0
    for j,other in ipairs(nodes) do
        if node.tree==other.tree and other.row<node.row then earlier=earlier+ranks[j] end
    end
    return earlier>=5*node.row
end

function AO.ParseTalentPath(text)
    if type(text)~="string" or #text>200 then return end
    local token,base,path=text:match("^AT1;([A-Z]+);(%d+);(%d+);END$")
    local nodes=token and pathRules[token]
    if not nodes or #base~=#nodes or #path%2~=0 then return end
    local ranks,steps,spent={},{},0
    for i=1,#nodes do
        ranks[i]=tonumber(base:sub(i,i))
        spent=spent+ranks[i]
    end
    if spent+#path/2>51 then return end
    for i,rank in ipairs(ranks) do
        if rank>0 and not allowed(nodes,ranks,i) then return end
    end
    for pos=1,#path,2 do
        local i=tonumber(path:sub(pos,pos+1))
        if not nodes[i] then return end
        ranks[i]=ranks[i]+1
        if not allowed(nodes,ranks,i) then return end
        steps[#steps+1]={index=i,rank=ranks[i],level=spent+10+#steps}
    end
    return {token=token,base=base,steps=steps,nodes=nodes,spent=spent}
end

function AO.ReadTalentPath(plan)
    if InCombatLockdown() then return nil,"Check again after combat." end
    local _,token=UnitClass("player")
    if public(token)~=plan.token then return nil,"Wrong class. Copy this character's path." end
    local level=public(UnitLevel("player"))
    assert(type(level)=="number" and level>=1 and level<=60 and level%1==0)
    local t=AO.collectors.talents()
    if t.staged_changes_observed~=false then return nil,"Check pending edits in Talents." end
    local defs=t.definition_allocation.definitions
    local actual,seen,spent={},{},0
    local entries=0
    for _ in pairs(defs) do entries=entries+1 end
    assert(entries==#plan.nodes and t.observed_node_count==#plan.nodes)
    for i,node in ipairs(plan.nodes) do
        local d=defs[tostring(node.id)]
        assert(d.max_rank==node.cap and not seen[d.node_id])
        seen[d.node_id]=true
        actual[i]=d.purchased_rank
        spent=spent+actual[i]
    end
    local done=spent-plan.spent
    local mismatch="Ranks differ. Capture again and revise the path."
    if done<0 or done>#plan.steps or spent>math.max(0,level-9) then return nil,mismatch end
    for j=done,1,-1 do
        local i=plan.steps[j].index
        actual[i]=actual[i]-1
    end
    for i,rank in ipairs(actual) do
        if rank~=tonumber(plan.base:sub(i,i)) then return nil,mismatch end
    end
    return done,level
end

local function activeQuest(id)
    return public(C_QuestLog.IsOnQuest(id))==true and public(C_QuestLog.IsFailed(id))==false
end

local function objectiveDone(check)
    local api=C_QuestLog
    if not activeQuest(check.id) then return false end
    local rows=public(api.GetQuestObjectives(check.id))
    local size=public(api.GetNumQuestObjectives(check.id))
    if type(rows)~="table" or #rows~=size or size>64 then return false end
    local matches,goals=0,{}
    for i=1,size do
        local row=public(rows[i])
        local kind=public(row.type)
        if type(kind)~="string" or kind=="" then return false end
        if kind==check.kind then
            if check.goal then
                local goal=public(row.numRequired)
                if type(goal)~="number" or goal<1 or goal>9999999 or goal%1~=0 or goals[goal] then return false end
                goals[goal]=true
                if goal==check.goal and (public(row.finished)~=true or public(row.numFulfilled)~=goal) then return false end
            elseif public(row.finished)~=true then return false end
            matches=matches+1
        end
    end
    return matches==check.count and (not check.goal or goals[check.goal]==true)
end

-- Count actual bag stacks once per update. Bank contents are not carried.
local function inventory(hunt)
    local counts={}
    local last=public(NUM_TOTAL_EQUIPPED_BAG_SLOTS) or public(NUM_BAG_SLOTS)
    assert(type(last)=="number" and last%1==0 and last>=0 and last<=64)
    for bag=0,last do
        local size=public(C_Container.GetContainerNumSlots(bag))
        assert(type(size)=="number" and size%1==0 and size>=0 and size<=1024)
        for slot=1,size do
            local item=public(C_Container.GetContainerItemInfo(bag,slot))
            if item then
                local id,n=public(item.itemID),public(item.stackCount)
                assert(not public(item.isLocked) and type(id)=="number" and id>0 and id%1==0
                    and type(n)=="number" and n%1==0 and n>=1 and n<=4294967295)
                counts[id]=(counts[id] or 0)+n
            end
        end
    end
    if hunt then
        local function equipped(slot)
            local id=public(GetInventoryItemID("player",slot))
            if id then counts[id]=1 end -- Hunts only need one copy.
        end
        for slot=1,19 do equipped(slot) end
        if C_Container.ContainerIDToInventoryID then
            for bag=1,last do
                local slot=public(C_Container.ContainerIDToInventoryID(bag))
                if type(slot)=="number" and slot%1==0 and slot>19 and slot<=255 then equipped(slot) end
            end
        end
    end
    return counts
end

local function itemName(id)
    local name=public(C_Item.GetItemInfo(id))
    if type(name)=="string" and #name<=23 and not name:find("[|%c]") then return name end
end

-- Match the desk's purchaseQuote: copper, surplus, then merchant slot.
local function bundleQuote(need,offers)
    if need>1000 then return end
    local best={[0]={cost=0,units=0}}
    for n=1,need do
        local pick
        for _,offer in ipairs(offers) do
            local prior=best[math.max(0,n-offer.bundle_size)]
            if prior then
                local cost,units=prior.cost+offer.price_copper,prior.units+offer.bundle_size
                if cost<=9007199254740991 and (not pick or cost<pick.cost or
                    cost==pick.cost and (units<pick.units or units==pick.units and offer.slot<pick.offer.slot)) then
                    pick={cost=cost,units=units,offer=offer,prior=prior}
                end
            end
        end
        best[n]=pick
    end
    local pick=best[need]
    if not pick then return end
    local result={cost=pick.cost,units=pick.units,slots={},sizes={}}
    while pick.offer do
        local slot=pick.offer.slot
        result.slots[slot]=(result.slots[slot] or 0)+1
        result.sizes[slot]=pick.offer.bundle_size
        pick=pick.prior
    end
    return result
end

local function coins(n)
    return ("%.0fg %ds %dc"):format(math.floor(n/10000),math.floor(n/100)%100,n%100)
end

function AO.ShopChecklist(checks)
    assert(not InCombatLockdown())
    local before=AO.CarriedCounts()
    local first=AO.collectors.merchant_stock()
    local stock=AO.CarriedCounts()
    local second=AO.collectors.merchant_stock()
    local offers={}
    for key,row in pairs(first) do
        local other=assert(second[key])
        for _,field in ipairs({"item_id","currency_id","available","price_copper","bundle_size","extended_cost"}) do
            assert(row[field]==other[field])
        end
        if row.item_id and row.available==-1 and not row.extended_cost then
            row.slot=tonumber(key)
            local group=offers[row.item_id] or {}
            group[#group+1]=row
            offers[row.item_id]=group
        end
    end
    for key in pairs(second) do assert(first[key]) end
    local result={lines={},missing=0,cost=0,limited=0,overflow=0}
    for _,check in ipairs(checks) do
        assert(before[check.id]==stock[check.id])
        local need=check.count-(stock[check.id] or 0)
        if need>0 then
            result.missing=result.missing+1
            local quote=offers[check.id] and bundleQuote(need,offers[check.id])
            if quote then
                quote.id,quote.need=check.id,need
                result.lines[#result.lines+1]=quote
                result.cost=result.cost+quote.cost
                assert(result.cost<=9007199254740991)
            elseif offers[check.id] then
                if need>1000 then result.limited=result.limited+1 else result.overflow=result.overflow+1 end
            end
        end
    end
    assert(not InCombatLockdown())
    return result
end

local function shopPage(report,page)
    local lines={}
    for _,q in ipairs(report.lines) do
        local ok,name=pcall(itemName,q.id)
        local slots={}
        for slot in pairs(q.slots) do slots[#slots+1]=slot end
        table.sort(slots)
        local parts={}
        for _,slot in ipairs(slots) do
            parts[#parts+1]="Slot "..slot..": "..q.slots[slot].." x "..q.sizes[slot]
        end
        lines[#lines+1]=(ok and name or "Item #"..q.id).." - need "..q.need..", buy "..q.units..
            " total ("..coins(q.cost)..")\n"..table.concat(parts," / ")
    end
    local pages=math.max(1,math.ceil(#lines/4))
    page=(page-1)%pages+1
    local body=#lines>0 and table.concat(lines,"\n",page*4-3,math.min(#lines,page*4)) or
        (report.missing==0 and "All materials in bags." or report.limited+report.overflow>0 and "Matching offers could not be priced." or "No matching unlimited coin offers.")
    local title=("Shop list %d/%d - %s"):format(page,pages,#report.lines>0 and coins(report.cost) or "No subtotal")
    if report.limited>0 then body=body.."\nAbove 1,000-unit quote limit: "..report.limited end
    if report.overflow>0 then body=body.."\nCost too large to quote: "..report.overflow end
    body=body.."\nPriced "..#report.lines.." of "..report.missing.." missing items. Bundles x size. Unlimited coin offers only."..
        "\nSnapshot. Check bank stock first. Click to "..(pages>1 and "refresh and cycle." or "refresh.")
    return title,body,page
end

local function complete(row,turned,counts)
    if row.stock then
        for _,check in ipairs(row.checks) do
            if not counts or (counts[check.id] or 0)<check.count then return false end
        end
        return true
    end
    for _,check in ipairs(row.checks) do
        if not turned[check.id] then
            if not check.kind then return false end
            local ok,done=pcall(objectiveDone,check)
            if not ok or not done then return false end
        end
    end
    return true
end

local arrivalRadius=8
local function point(row,index,count,radius,clearRadius)
    if not TomTom or type(TomTom.AddWaypoint)~="function" then return "Enable TomTom for directions." end
    if row.checklist then return "This list has no map points." end
    local title=("AO %d/%d - %s"):format(index,count,row.label)
    local uid=TomTom:AddWaypoint(row.map,row.x,row.y,
        {title=title,from="Azeroth Operator",persistent=false,crazy=false,silent=true,
         arrivaldistance=radius,cleardistance=clearRadius~=nil and clearRadius or radius})
    if not uid then return "TomTom did not confirm a pin." end
    if type(TomTom.SetCrazyArrow)=="function" then
        TomTom:SetCrazyArrow(uid,radius or (type(uid)=="table" and uid.arrivaldistance or nil),title)
        return "Sent stop "..index.." to TomTom. Check the arrow.",true
    end
    return "Pin added. TomTom arrow unavailable."
end

local function openBook(panel,button,height,launcher)
    local ui=AO.NativeUI
    local width=344
    height=math.max(502,height or 502)
    local book,content
    local function placeBeside()
        if book.aoUserDragged then return end
        book:ClearAllPoints()
        local right=type(panel.GetRight)=="function" and panel:GetRight()
        local screenW=UIParent and type(UIParent.GetWidth)=="function" and UIParent:GetWidth()
        if right and screenW and right+width+12>screenW then
            book:SetPoint("TOPRIGHT",panel,"TOPLEFT",-8,0)
        else
            book:SetPoint("TOPLEFT",panel,"TOPRIGHT",8,0)
        end
    end
    if ui and ui.window then
        book,content=ui.window("AzerothOperatorRouteBook",UIParent or panel,width,height,
            "Route book","Interface\\Icons\\INV_Misc_Book_11",
            "IG_ABILITY_OPEN","IG_ABILITY_CLOSE")
        placeBeside()
        ui.hook(book,"OnDragStart",function() if book.aoMoving then book.aoUserDragged=true end end)
        if book.aoDragBar then ui.hook(book.aoDragBar,"OnDragStart",function() if book.aoMoving then book.aoUserDragged=true end end) end
        ui.inset(book,-66,82)
        ui.inset(book,-154,156)
        ui.inset(book,-316,118)
    else
        book=CreateFrame("Frame","AzerothOperatorRouteBook",UIParent or panel)
        book:SetSize(width,height)
        book:SetPoint("TOP",panel,"TOP",0,-79)
        book:SetFrameStrata("DIALOG")
        book:EnableMouse(true)
        local leather=book:CreateTexture(nil,"BACKGROUND")
        leather:SetAllPoints()
        leather:SetTexture("Interface\\DialogFrame\\UI-DialogBox-Background")
        content=book
    end
    local function line(y,font,text)
        local label=content:CreateFontString(nil,"OVERLAY",font)
        label:SetPoint("TOP",content,"TOP",0,y)
        label:SetWidth(300)
        label:SetText(text)
        return label
    end
    -- Preserve label order (n+1..n+9) for route tests while using Blizzard native headings.
    if ui and ui.heading then
        ui.heading(content,-72,"Import Route")
    else
        line(-10,"GameFontNormalLarge","Route book")
    end
    local subtitle=content:CreateFontString(nil,"OVERLAY","GameFontHighlightSmall")
    if book.aoHasNativeTitle then
        subtitle:SetPoint("TOPLEFT",content,"TOPLEFT",64,-34)
        subtitle:SetWidth(264)
    else
        subtitle:SetPoint("TOPLEFT",content,"TOPLEFT",18,-34)
        subtitle:SetWidth(308)
    end
    if type(subtitle.SetJustifyH)=="function" then subtitle:SetJustifyH("LEFT") end
    subtitle:SetText("Paste a route, checklist or talent path.")
    local input=CreateFrame("EditBox",nil,content,"InputBoxTemplate")
    input:SetSize(284,20)
    input:SetPoint("TOP",content,"TOP",3,-91)
    input:SetAutoFocus(false)
    input:SetMaxLetters(8193)
    input:SetScript("OnEscapePressed",function(self) self:ClearFocus() end)
    local title=line(-178,"GameFontNormal","")
    local coords=line(-204,"GameFontHighlightSmall","")
    local feedback=line(-274,"GameFontNormalSmall","")
    local heading=line(-322,"GameFontNormal","Coming up")
    if ui and ui.divider then ui.divider(content,-337,304) end
    local upcoming=line(-344,"GameFontHighlightSmall","")
    local state=line(-440,"GameFontHighlightSmall","")
    local anchor=type(launcher)=="function" and launcher() or launcher
    local pill=ui and ui.tooltipPill and ui.tooltipPill(anchor)
    local progressHost=pill or anchor
    local progress=progressHost:CreateFontString(nil,"OVERLAY","GameFontNormalSmall")
    if pill then
        progress:SetPoint("CENTER",pill,"CENTER",0,0)
        progress:SetWidth(156)
    else
        progress:SetPoint("TOP",anchor,"BOTTOM",0,-4)
    end
    local function setProgress(text)
        progress:SetText(text)
        if not pill then return end
        if text and text~="" then
            -- Show before measuring so live WoW computes laid-out wrapped FontString height.
            pill:Show()
            local sw=type(progress.GetStringWidth)=="function" and progress:GetStringWidth() or 110
            local sh=type(progress.GetStringHeight)=="function" and progress:GetStringHeight() or 14
            pill:SetSize(math.max(88,math.min(176,math.ceil(sw)+18)),math.max(22,math.ceil(sh)+10))
        else
            pill:Hide()
        end
    end
    if ui and ui.heading then ui.heading(content,-160,"Active Stop") end
    if ui and ui.window and not book.aoHasNativeTitle then
        line(-8,"GameFontNormalLarge","Route book")
    end
    if ui and ui.hook then
        ui.hook(book,"OnHide",function() input:ClearFocus() end)
        ui.hook(book,"OnShow",placeBeside)
    end
    local function bookVisible()
        if type(book.IsVisible)=="function" then return book:IsVisible() end
        return book:IsShown()
    end
    local rows,index,back,nextStop,send,follow
    local following,turned,watching=false,{},false
    local counts,more,page,shopIndex,shopOpen
    local function closeShop()
        if shopOpen and GameTooltip then GameTooltip:Hide() end
        shopOpen,shopIndex=nil,nil
    end
    local function showShop()
        if not GameTooltip then return end
        local ok,report=pcall(AO.ShopChecklist,rows[index].checks)
        local header,body="Shop list","Open merchant goods and wait for bag changes. No purchase is made."
        if ok then header,body,shopIndex=shopPage(report,(shopIndex or 0)+1) else shopIndex=nil end
        GameTooltip:SetOwner(send,"ANCHOR_RIGHT")
        GameTooltip:SetText(header)
        GameTooltip:AddLine(body,1,1,1,true)
        GameTooltip:Show()
        shopOpen=true
    end
    local function scan()
        counts=nil
        if not rows or not rows[1].stock or InCombatLockdown() then return end
        local ok,result=pcall(inventory,rows[1].checks[1].kind=="hunt")
        if ok then counts=result end
    end
    local function showStock(row)
        local missing={}
        for _,check in ipairs(row.checks) do
            if not counts or (counts[check.id] or 0)<check.count then missing[#missing+1]=check end
        end
        if row.checklist then
            local status=counts and ((#row.checks-#missing).."/"..#row.checks.." covered") or "Counts unavailable"
            coords:SetText(status.." - carried stacks only")
            local hint=""
            if counts and missing[1] then
                local first=missing[1]
                local ok,name=pcall(itemName,first.id)
                hint="\n"..(first.count-(counts[first.id] or 0)).." x "..(ok and name or "#"..first.id)
            end
            setProgress(following and ("Bags: "..status..hint) or "")
        end
        local pages=math.max(1,math.ceil(#missing/3))
        if not page or page>pages then page=1 end
        local lines={}
        for i=3*page-2,math.min(3*page,#missing) do
            local check=missing[i]
            local ok,name=pcall(itemName,check.id)
            local have=counts and (counts[check.id] or 0) or "?"
            lines[#lines+1]=have.."/"..check.count.."  "..(ok and name or "#"..check.id)
        end
        heading:SetText(not counts and "Counts unavailable" or #missing==0 and (row.checklist and "All materials in bags" or "Stop covered") or
            (row.checks[1].kind=="hunt" and "Bags and equipment" or "In bags").." - "..#missing.." missing")
        upcoming:SetText(table.concat(lines,"\n"))
        if pages>1 then
            more:SetText("More items  "..page.."/"..pages)
            more:Show()
        else more:Hide() end
    end
    local plan
    local function showPath()
        local ok,done,level=pcall(AO.ReadTalentPath,plan)
        setProgress("")
        more:Hide()
        state:SetText("Guidance only. Spend points in Talents. Check after each change.")
        if not ok or not done then
            title:SetText("Talent path paused")
            coords:SetText("")
            feedback:SetText(ok and level or "Full ranks unavailable. Check again.")
            heading:SetText("")
            upcoming:SetText("")
            if following then setProgress("Talents: check path") end
            return
        end
        local step=plan.steps[done+1]
        local node=step and plan.nodes[step.index]
        title:SetText(node and (node.name.."  "..step.rank.."/"..node.cap) or "Talent path complete")
        coords:SetText(node and (node.tree.." - row "..(node.row+1).." - level "..math.max(level,step.level)) or "")
        feedback:SetText(done.."/"..#plan.steps.." planned points confirmed."..
            (not watching and " Click Check to refresh." or ""))
        heading:SetText(step and "Next points" or "All planned ranks match")
        local lines={}
        for i=done+2,math.min(done+4,#plan.steps) do
            local s=plan.steps[i]
            lines[#lines+1]=math.max(level,s.level).." - "..plan.nodes[s.index].name.." "..s.rank
        end
        upcoming:SetText(table.concat(lines,"\n"))
        if following then
            setProgress(node and ("Level "..math.max(step.level,level).."\n"..node.name.." "..step.rank) or "Talent path complete")
        end
    end
    local function nextSpot()
        if not following or not rows then return false end
        local a,b=rows[index],rows[index+1]
        if not b or a.stock or not a.checks or #a.checks~=1 or not b.checks or #b.checks~=1 then return false end
        local x,y=a.checks[1],b.checks[1]
        return x.kind and (x.count==1 or x.goal) and x.kind==y.kind and x.id==y.id
            and x.count==y.count and x.goal==y.goal
    end
    local mapButton,pinLibrary
    local markers={}
    local function clearMap()
        if pinLibrary then pcall(pinLibrary.RemoveAllWorldMapIcons,pinLibrary,markers) end
        for _,marker in ipairs(markers) do marker:Hide() end
        pinLibrary=nil
    end
    local function stylePin(marker,active)
        local r,g,b=active and 0.78 or 0.12,active and 0.16 or 0.10,active and 0.12 or 0.08
        if type(marker.plate.SetVertexColor)=="function" then
            marker.plate:SetVertexColor(r,g,b,0.96)
        else
            marker.plate:SetColorTexture(r,g,b,0.96)
        end
        if marker.ring and type(marker.ring.SetVertexColor)=="function" then
            marker.ring:SetVertexColor(active and 1 or 0.80,active and 0.86 or 0.68,active and 0.36 or 0.48,1)
        end
    end
    local function drawRoute()
        local pins=LibStub and LibStub("HereBeDragons-Pins-2.0",true)
        if not pins then return 0 end
        pinLibrary=pins
        local placed=0
        for i,row in ipairs(rows) do
            local marker=markers[i]
            if not marker then
                marker=CreateFrame("Frame",nil,UIParent)
                marker:Hide()
                marker:SetSize(26,26)
                marker.plate=marker:CreateTexture(nil,"BACKGROUND")
                marker.plate:SetSize(22,22)
                marker.plate:SetPoint("CENTER")
                if type(marker.CreateMaskTexture)=="function" and type(marker.plate.AddMaskTexture)=="function" then
                    marker.plate:SetColorTexture(1,1,1,1)
                    local mMask=marker:CreateMaskTexture()
                    mMask:SetAllPoints(marker.plate)
                    mMask:SetTexture("Interface\\CharacterFrame\\TempPortraitAlphaMask","CLAMPTOBLACKADDITIVE","CLAMPTOBLACKADDITIVE")
                    marker.plate:AddMaskTexture(mMask)
                else
                    marker.plate:SetTexture("Interface\\CharacterFrame\\TempPortraitAlphaMask")
                end
                marker.ring=marker:CreateTexture(nil,"OVERLAY")
                marker.ring:SetSize(31,31)
                marker.ring:SetPoint("CENTER",marker.plate,"CENTER")
                marker.ring:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")
                marker.ring:SetTexCoord(0,0.6,0,0.6)
                marker.number=marker:CreateFontString(nil,"OVERLAY","GameFontNormalSmall")
                marker.number:SetPoint("CENTER")
                marker.number:SetText(tostring(i))
                markers[i]=marker
            end
            stylePin(marker,i==index)
            if pins:AddWorldMapIconMap(markers,marker,row.map,row.x,row.y,3)~=false then placed=placed+1 end
        end
        return placed
    end
    local function showMap()
        local row=rows and rows[index]
        if not row or row.checklist or InCombatLockdown() then return end
        clearMap()
        local ok,opened=pcall(function() return C_Map.OpenWorldMap(row.map) end)
        if not ok or opened==false then
            feedback:SetText("World map unavailable. Use Point for TomTom.")
            return
        end
        local api=OpenMapAPI
        pcall(function()
            if api and api.major==1 and api.IsStitched() then
                local u,v=api.WorldFromMap(row.map,row.x,row.y)
                if u and v then api.ShowWorld(u,v) end
            end
        end)
        local success,count=pcall(drawRoute)
        if not success or count==0 then clearMap();count=0 end
        feedback:SetText(count==0 and "Map opened without pins. Enable TomTom and reload." or
            ("Map pins: %d/%d. Clear removes route numbers."):format(count,#rows))
        if count==#rows then book:Hide();panel:Hide() end
    end
    local function preview(message)
        local row=rows and rows[index]
        title:SetText(row and row.label or "No route loaded")
        coords:SetText(row and not row.checklist and ("%d/%d   Map %d   %.2f, %.2f"):format(index,#rows,row.map,row.x*100,row.y*100) or "")
        back:SetEnabled(row~=nil and index>1)
        nextStop:SetEnabled(row~=nil and index<#rows)
        if pinLibrary then
            for i,marker in ipairs(markers) do
                stylePin(marker,i==index)
            end
        end
        mapButton:SetEnabled(row~=nil and not row.checklist)
        send:SetEnabled(row~=nil or plan~=nil)
        send:SetText(plan and "Check" or row and row.checklist and "Shop list" or "Point")
        setProgress(following and rows and ("Route %d/%d"):format(index,#rows) or "")
        follow:SetEnabled(watching or (row~=nil and not row.checks))
        follow:SetText(following and "Pause" or (plan or row and row.checklist) and "Watch" or "Follow")
        if plan then showPath();return end
        local grouped=false
        for _,check in ipairs(row and row.checks or {}) do
            if check.count and check.count>1 and not check.goal then grouped=true end
        end
        if row and row.stock then
            state:SetText(row.checklist and "Before crafting only. Withdraw bank stock first. Pause before spending." or
                following and "Following inventory changes. Pause before spending materials." or
                "Follow checks live quantities. Withdraw planned bank stock first.")
            feedback:SetText(message)
            showStock(row)
            return
        end
        if nextSpot() then
            more:SetText("Try next spot")
            more:Show()
        else more:Hide() end
        heading:SetText(nextSpot() and "Next search spot" or "Coming up")
        state:SetText(row and not row.checks and (following and "Within 8 yards, point to the next stop. Check loot yourself." or
            "Follow advances on arrival within 8 yards. Back and Next pause it.") or
            following and grouped and "Needs all counters of this type. For another location use Next, then Follow." or
            following and "Following quest progress until paused or reloaded." or
            watching and "Follow updates TomTom after quest progress. Back and Next pause it." or
            "Manual route. Clear leaves existing pins on the map.")
        feedback:SetText(message)
        local lines={}
        if row then
            for i=index+1,math.min(index+(nextSpot() and 1 or 2),#rows) do
                lines[#lines+1]=i..". "..rows[i].label
            end
        end
        upcoming:SetText(#lines>0 and table.concat(lines,"\n\n") or (row and "Last stop" or "No stops"))
    end
    local function dispatch()
        if following and rows[index].checks and not rows[index].stock then
            for _,check in ipairs(rows[index].checks) do
                if check.kind and not turned[check.id] then
                    local ok,active=pcall(activeQuest,check.id)
                    if not ok or not active then
                        following=false
                        preview("Paused. Check that the quest is active and has not failed.")
                        return
                    end
                end
            end
        end
        local function radiusNow()
            local mounted = type(IsMounted)=="function" and IsMounted()
            return (not issecretvalue or not issecretvalue(mounted)) and mounted==true and 10 or arrivalRadius
        end
        local radius=following and not rows[index].checks and radiusNow() or nil
        local clearRadius=radius
        if radius then
            local ok,near=pcall(function()
                local hbd=LibStub and LibStub("HereBeDragons-2.0",true)
                if type(hbd)~="table" or type(hbd.GetZoneDistance)~="function" then return false end
                local row=rows[index]
                if type(hbd.GetPlayerZonePosition)=="function" then
                    local px,py,pmap=hbd:GetPlayerZonePosition()
                    if (not issecretvalue or not issecretvalue(px) and not issecretvalue(py) and not issecretvalue(pmap))
                        and type(px)=="number" and type(py)=="number" and pmap==row.map then
                        local d=hbd:GetZoneDistance(pmap,px,py,row.map,row.x,row.y)
                        if (not issecretvalue or not issecretvalue(d)) and type(d)=="number" and d>=0 and d<=radius then
                            return true
                        end
                    end
                end
                local prev=rows[index-1]
                if prev and prev.map==row.map then
                    local d=hbd:GetZoneDistance(prev.map,prev.x,prev.y,row.map,row.x,row.y)
                    if (not issecretvalue or not issecretvalue(d)) and type(d)=="number" and d>=0 then
                        return d<=radius
                    end
                end
                return false
            end)
            if ok and near then clearRadius=0 end
        end
        local ok,message,sent=pcall(point,rows[index],index,#rows,radius,clearRadius)
        if not ok or not sent then following=false end
        preview(ok and message or "TomTom unavailable. Check the map and retry.")
    end
    -- A new token invalidates pending callbacks even if Follow resumes immediately.
    local arrivalToken
    function AO.PauseRoute()
        if following and rows and not rows[1].checklist then
            following=false
            arrivalToken=nil
            preview("Paused for other directions. Click Follow to resume.")
        end
    end
    local function followArrival()
        local token={}
        arrivalToken=token
        local last
        local function pause()
            following=false
            preview("Arrival unavailable. Check TomTom and HereBeDragons or use Point.")
        end
        local function sample()
            local hbd=LibStub and LibStub("HereBeDragons-2.0",true)
            assert(type(hbd)=="table" and type(hbd.GetPlayerZonePosition)=="function" and type(hbd.GetZoneDistance)=="function")
            local x,y,map=hbd:GetPlayerZonePosition()
            local function valid(v)
                return (not issecretvalue or not issecretvalue(v)) and type(v)=="number" and v>=0 and v<=1
            end
            local row=rows[index]
            if not valid(x) or not valid(y) or (issecretvalue and issecretvalue(map)) or map~=row.map then return end
            local function distance(a,b)
                local d=hbd:GetZoneDistance(map,x,y,map,a,b)
                if (not issecretvalue or not issecretvalue(d)) and d==nil then return nil end
                assert((not issecretvalue or not issecretvalue(d)) and type(d)=="number" and d>=0)
                return d
            end
            local mounted = type(IsMounted)=="function" and IsMounted()
            local r = (not issecretvalue or not issecretvalue(mounted)) and mounted==true and 10 or arrivalRadius
            local dist=distance(row.x,row.y)
            if not dist or dist>r then return end
            -- Do not consume a cluster of nearby stops while standing still after triggering a stop.
            if last and last.map==map then
                local moved=distance(last.px,last.py)
                if not moved then return end
                if moved<2 then
                    local fromPrevStop=distance(last.sx,last.sy)
                    if not (dist<2 and fromPrevStop and fromPrevStop>=2) then return end
                end
            end
            last={px=x,py=y,sx=row.x,sy=row.y,map=map}
            return true
        end
        local function schedule(callback)
            if following and (not C_Timer or not pcall(C_Timer.After,0.3,callback)) then pause() end
        end
        local function tick()
            if token~=arrivalToken or not following or not rows or rows[1].checks then return end
            if not InCombatLockdown() then
                local ok,near=pcall(sample)
                if not ok then pause();return end
                if near then
                    if index==#rows then
                        following=false
                        preview("End of route. Check your bags and objectives.")
                        return
                    end
                    index=index+1
                    dispatch()
                end
            end
            schedule(tick)
        end
        local okHbd,hbd=pcall(function() return LibStub and LibStub("HereBeDragons-2.0",true) end)
        if not C_Timer or type(C_Timer.After)~="function" or not okHbd or type(hbd)~="table"
            or type(hbd.GetPlayerZonePosition)~="function" or type(hbd.GetZoneDistance)~="function" then
            pause();return
        end
        dispatch()
        schedule(tick)
    end
    local function advance(start)
        if not following or InCombatLockdown() then return end
        local previous=index
        scan()
        if rows[index].checklist then
            if start then preview("Watching bags. Close the book to keep the counter under Azeroth.")
            else showStock(rows[index]) end
            return
        end
        while complete(rows[index],turned,counts) do
            if index==#rows then
                following=false
                preview("No more stops. Existing pins stay on the map.")
                return
            end
            index=index+1
        end
        if start or index~=previous then
            page=1
            dispatch()
        elseif rows[index].stock then showStock(rows[index]) end
    end
    book:SetScript("OnEvent",function(_,event,id)
        if not watching then return end
        closeShop()
        if plan then
            if following or bookVisible() then showPath() end
            return
        end
        if event=="QUEST_TURNED_IN" and (not issecretvalue or not issecretvalue(id)) and type(id)=="number" then
            turned[id]=true
        end
        if not following and rows[1].stock and bookVisible() and not InCombatLockdown() then
            scan()
            showStock(rows[index])
        end
        advance(false)
    end)
    local function reset()
        arrivalToken=nil
        clearMap()
        closeShop()
        plan=nil
        following,turned,rows,counts,page=false,{},nil,nil,1
        if watching then book:UnregisterAllEvents() end
        watching=false
    end
    local function half(x,y,name,hint,action)
        local b=button(book,y,name,hint,action)
        b:SetSize(142,22)
        b:ClearAllPoints()
        b:SetPoint("TOP",content,"TOP",x,y)
        return b
    end
    half(-74,-118,"Load","Preview the stops in order. No pin is sent.",function()
        input:ClearFocus()
        reset()
        rows,index=AO.ParseRouteBook(input:GetText()),1
        if not rows then plan=AO.ParseTalentPath(input:GetText()) end
        if plan or rows and rows[1].checks then
            watching=pcall(function()
                if plan then
                    assert(book:RegisterEvent("PLAYER_LEVEL_UP")~=false)
                    assert(book:RegisterEvent("PLAYER_REGEN_DISABLED")~=false)
                    local function subscribe(event) assert(book:RegisterEvent(event)~=false) end
                    local traits=pcall(subscribe,"TRAIT_CONFIG_UPDATED")
                    local talents=pcall(subscribe,"PLAYER_TALENT_UPDATE")
                    assert(traits or talents)
                elseif rows[1].stock then
                    assert(book:RegisterEvent("BAG_UPDATE_DELAYED")~=false)
                    if rows[1].checklist then
                        for _,event in ipairs({"MERCHANT_CLOSED","MERCHANT_UPDATE","PLAYER_REGEN_DISABLED"}) do
                            pcall(book.RegisterEvent,book,event)
                        end
                    end
                    if rows[1].checks[1].kind=="hunt" then assert(book:RegisterEvent("PLAYER_EQUIPMENT_CHANGED")~=false) end
                else
                    assert(book:RegisterEvent("QUEST_TURNED_IN")~=false)
                    assert(book:RegisterEvent("QUEST_LOG_UPDATE")~=false)
                end
                assert(book:RegisterEvent("PLAYER_REGEN_ENABLED")~=false)
            end)
            if not watching then book:UnregisterAllEvents() end
        end
        scan()
        if plan then preview("");return end
        preview(rows and rows[1].checklist and (watching and "Watch for bag changes, even with the book closed." or "Live updates unavailable. Load again to refresh.") or
            watching and rows[1].stock and "Follow inventory changes or use Point for one stop." or
            watching and "Follow quest progress or use Point for one stop." or
            rows and "Use Point to select this stop in TomTom." or "Invalid route. Copy the entire route code again.")
    end)
    half(74,-118,"Clear","Forget the route. Existing TomTom pins stay on the map.",function()
        input:ClearFocus()
        input:SetText("")
        rows=nil
        preview("Route cleared.")
    end)
    back=half(-74,-222,"Back","Preview the previous stop without changing TomTom.",function()
        following=false
        index,page=index-1,1
        scan()
        preview("Preview only. Click Point for directions.")
    end)
    nextStop=half(74,-222,"Next","Preview the next stop without changing TomTom.",function()
        following=false
        index,page=index+1,1
        scan()
        preview("Preview only. Click Point for directions.")
    end)
    send=half(-74,-248,"Point","Send this stop to TomTom. No movement.",function()
        if plan then showPath() elseif rows[index].checklist then showShop() else dispatch() end
    end)
    send:SetScript("OnEnter",function()
        if rows and rows[index].checklist then showShop();return end
        if GameTooltip then
            GameTooltip:SetOwner(send,"ANCHOR_RIGHT")
            GameTooltip:SetText(plan and "Check" or "Point",1,0.82,0)
            GameTooltip:AddLine(plan and "Compare your current ranks with the planned path." or "Send this stop to TomTom. No movement.",1,1,1,true)
            GameTooltip:Show()
        end
    end)
    send:SetScript("OnLeave",function()
        closeShop()
        if GameTooltip then GameTooltip:Hide() end
    end)
    local close=half(-74,-470,"Close","Return to Azeroth. Keep the route until reload or logout.",function() end)
    close:SetScript("OnClick",function() input:ClearFocus(); book:Hide() end)
    follow=half(74,-248,"Follow","Plain routes advance within 8 yards. Other routes follow quest or bag updates. Works with the book closed. No movement.",function()
        following=not following
        if plan then preview("");return end
        if following and not rows[1].checks then followArrival()
        elseif following then advance(true) else preview("Paused. Click again to resume.") end
    end)
    more=button(book,-404,"More items","Cycle through missing items, or send the next location for the same objective to TomTom without pausing Follow.",function()
        if nextSpot() then
            if complete(rows[index],turned,counts) then advance(false);return end
            index=index+1
            dispatch()
            return
        end
        if not rows or not rows[index].stock then return end
        page=page+1
        showStock(rows[index])
    end)
    mapButton=half(74,-470,"Map","Open the game map at this stop. Show numbered route pins with TomTom or HereBeDragons. Clear removes the numbers.",showMap)
    local function onBookShow()
        if plan then showPath() elseif rows and rows[1].stock then scan(); showStock(rows[index]) end
    end
    if ui and ui.hook then ui.hook(book,"OnShow",onBookShow) else book:SetScript("OnShow",onBookShow) end
    input:SetScript("OnTextChanged",function()
        reset()
        preview("Load to preview this route.")
    end)
    if ui and ui.placeholder then ui.placeholder(input,"Paste route, checklist or talent path...") end
    preview("Routes last until reload or logout.")
    return book
end

function AO.RoutePanel(panel,button,paste,height,launcher,y)
    local book
    local rowY=y or -184
    local host=panel and panel.aoContent or panel
    local btnH=y and 22 or 28
    local launch=button(panel,rowY,"Route book","Paste a desktop route, bag checklist or talent path.",function()
        book=book or openBook(panel,button,height,launcher)
        book:Show()
    end)
    for i,b in ipairs({paste,launch}) do
        b:SetSize(142,btnH)
        b:ClearAllPoints()
        b:SetPoint("TOP",host,"TOP",i==1 and -74 or 74,rowY)
    end
end
