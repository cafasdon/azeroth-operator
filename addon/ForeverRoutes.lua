-- Ordered desktop routes live only in the menu. No SavedVariables or commands.
local _, AO = ...
if AO.family~="forever" or AO.variant~="live" or AO.interface~=16001 then return end

local function questKeys(keys)
    local checks,seen={},{}
    for token in (keys.."+"):gmatch("([^+]*)%+") do
        local tag,id,n=token:match("^([IM])([1-9]%d*):([1-9]%d?)$")
        if not tag then
            id=token:match("^T([1-9]%d*)$")
            tag="T"
        end
        if not id or #id>10 or tonumber(id)>4294967295 or (n and tonumber(n)>64)
            or seen[tag..id] or #checks>=32 then return end
        seen[tag..id]=true
        checks[#checks+1]={id=tonumber(id),count=tonumber(n),
            kind=tag=="I" and "item" or tag=="M" and "monster" or nil}
    end
    return checks
end

function AO.ParseRouteBook(text)
    if type(text)~="string" or #text>8192 then return end
    local version,count,pos=text:match("^AR([12]);([1-9]%d?);()")
    if version=="1" and #text>6000 then return end
    count=tonumber(count)
    if not count or count>64 then return end
    local rows,turnIn,expected={},nil,{}
    for i=1,count do
        local stop=text:find(";",pos,true)
        if not stop or stop-pos>560 then return end
        local map,x,y,label=text:sub(pos,stop-1):match("^(%d+),(%d+),(%d+),(.+)$")
        if not map or #map>6 or #x>5 or #y>5 then return end
        local checks
        if version=="2" then
            local keys
            keys,label=label:match("^([^,]+),(.+)$")
            checks=keys and questKeys(keys)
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
        rows[i]={map=map,x=x/10000,y=y/10000,label=label,checks=checks}
        pos=stop+1
    end
    if text:sub(pos)=="END" then return rows end
end

-- The desktop cannot attach a particular counter to an entity. Require
-- every counter in the same category, including ones at other stops.
local function public(value)
    assert(not issecretvalue or not issecretvalue(value))
    return value
end

local function objectiveDone(check)
    local api=C_QuestLog
    if public(api.IsOnQuest(check.id))~=true or public(api.IsFailed(check.id))~=false then return false end
    local rows=public(api.GetQuestObjectives(check.id))
    local size=public(api.GetNumQuestObjectives(check.id))
    if type(rows)~="table" or #rows~=size or size>64 then return false end
    local matches=0
    for i=1,size do
        local row=public(rows[i])
        local kind=public(row.type)
        if type(kind)~="string" or kind=="" then return false end
        if kind==check.kind then
            if public(row.finished)~=true then return false end
            matches=matches+1
        end
    end
    return matches==check.count
end

local function complete(row,turned)
    for _,check in ipairs(row.checks) do
        if not turned[check.id] then
            if not check.kind then return false end
            local ok,done=pcall(objectiveDone,check)
            if not ok or not done then return false end
        end
    end
    return true
end

local function point(row,index,count)
    if not TomTom or type(TomTom.AddWaypoint)~="function" then return "Enable TomTom for directions." end
    local title=("AO %d/%d - %s"):format(index,count,row.label)
    local uid=TomTom:AddWaypoint(row.map,row.x,row.y,
        {title=title,from="Azeroth Operator",persistent=false,crazy=false,silent=true})
    if not uid then return "TomTom did not confirm a pin." end
    if type(TomTom.SetCrazyArrow)=="function" then
        TomTom:SetCrazyArrow(uid,uid.arrivaldistance,title)
        return "Sent stop "..index.." to TomTom. Check the arrow.",true
    end
    return "Pin added. TomTom arrow unavailable."
end

local function openBook(panel,button,height,launcher)
    local book=CreateFrame("Frame",nil,panel)
    book:SetSize(318,height)
    book:SetPoint("TOP",0,-79)
    book:SetFrameStrata("FULLSCREEN_DIALOG")
    book:EnableMouse(true)
    local border=book:CreateTexture(nil,"BACKGROUND")
    border:SetAllPoints()
    border:SetColorTexture(0.83,0.63,0.32,1)
    local plate=book:CreateTexture(nil,"BORDER")
    plate:SetSize(314,height-4)
    plate:SetPoint("CENTER")
    plate:SetColorTexture(0.10,0.07,0.05,1)
    local leather=book:CreateTexture(nil,"ARTWORK")
    leather:SetSize(314,height-4)
    leather:SetPoint("CENTER")
    leather:SetTexture("Interface\\DialogFrame\\UI-DialogBox-Background")
    local function line(y,font,text)
        local label=book:CreateFontString(nil,"OVERLAY",font)
        label:SetPoint("TOP",0,y)
        label:SetWidth(290)
        label:SetText(text)
        return label
    end
    line(-10,"GameFontNormalLarge","Route book")
    line(-36,"GameFontHighlightSmall","Paste an ordered route from the desk. Load to preview.")
    local input=CreateFrame("EditBox",nil,book,"InputBoxTemplate")
    input:SetSize(277,24)
    input:SetPoint("TOP",3,-54)
    input:SetAutoFocus(false)
    input:SetMaxLetters(8193)
    input:SetScript("OnEscapePressed",function(self) self:ClearFocus() end)
    local title=line(-122,"GameFontNormal","")
    local coords=line(-178,"GameFontHighlightSmall","")
    local feedback=line(-272,"GameFontHighlightSmall","")
    line(-310,"GameFontNormal","Coming up")
    local upcoming=line(-334,"GameFontHighlightSmall","")
    local state=line(78-height,"GameFontHighlightSmall","")
    local progress=launcher:CreateFontString(nil,"OVERLAY","GameFontNormalSmall")
    progress:SetPoint("TOP",launcher,"BOTTOM",0,-2)
    local rows,index,back,nextStop,send,follow
    local following,turned,watching=false,{},false
    local function preview(message)
        local row=rows and rows[index]
        title:SetText(row and row.label or "No route loaded")
        coords:SetText(row and ("%d/%d   Map %d   %.2f, %.2f"):format(index,#rows,row.map,row.x*100,row.y*100) or "")
        back:SetEnabled(row~=nil and index>1)
        nextStop:SetEnabled(row~=nil and index<#rows)
        send:SetEnabled(row~=nil)
        progress:SetText(following and ("Route %d/%d"):format(index,#rows) or "")
        follow:SetEnabled(watching)
        follow:SetText(following and "Pause" or "Follow")
        local grouped=false
        for _,check in ipairs(row and row.checks or {}) do
            if check.count and check.count>1 then grouped=true end
        end
        state:SetText(following and grouped and "Needs all counters of this type. For another location use Next, then Follow." or
            following and "Following quest progress until paused or reloaded." or
            watching and "Follow updates TomTom after quest progress. Back and Next pause it." or
            "Manual route. Clear leaves existing pins on the map.")
        feedback:SetText(message)
        local lines={}
        if row then
            for i=index+1,math.min(index+2,#rows) do
                lines[#lines+1]=i..". "..rows[i].label
            end
        end
        upcoming:SetText(#lines>0 and table.concat(lines,"\n\n") or (row and "Last stop" or "No stops"))
    end
    local function dispatch()
        local ok,message,sent=pcall(point,rows[index],index,#rows)
        if not ok or not sent then following=false end
        preview(ok and message or "TomTom unavailable. Check the map and retry.")
    end
    local function advance(start)
        if not following or InCombatLockdown() then return end
        local previous=index
        while complete(rows[index],turned) do
            if index==#rows then
                following=false
                preview("No more quest stops. Existing pins stay on the map.")
                return
            end
            index=index+1
        end
        if start or index~=previous then dispatch() end
    end
    book:SetScript("OnEvent",function(_,event,id)
        if not watching then return end
        if event=="QUEST_TURNED_IN" and (not issecretvalue or not issecretvalue(id)) and type(id)=="number" then
            turned[id]=true
        end
        advance(false)
    end)
    local function reset()
        following,turned,rows=false,{},nil
        if watching then book:UnregisterAllEvents() end
        watching=false
    end
    local function half(x,y,name,hint,action)
        local b=button(book,y,name,hint,action)
        b:SetSize(142,28)
        b:ClearAllPoints()
        b:SetPoint("TOP",x,y)
        return b
    end
    half(-74,-86,"Load","Preview the stops in order. No pin is sent.",function()
        input:ClearFocus()
        reset()
        rows,index=AO.ParseRouteBook(input:GetText()),1
        if rows and rows[1].checks then
            watching=pcall(function()
                book:RegisterEvent("QUEST_TURNED_IN")
                book:RegisterEvent("QUEST_LOG_UPDATE")
                book:RegisterEvent("PLAYER_REGEN_ENABLED")
            end)
            if not watching then book:UnregisterAllEvents() end
        end
        preview(watching and "Follow quest progress or use Point for one stop." or
            rows and "Use Point to select this stop in TomTom." or "Invalid route. Copy the entire route code again.")
    end)
    half(74,-86,"Clear","Forget the route. Existing TomTom pins stay on the map.",function()
        input:ClearFocus()
        input:SetText("")
        rows=nil
        preview("Route cleared.")
    end)
    back=half(-74,-200,"Back","Preview the previous stop without changing TomTom.",function()
        following=false
        index=index-1
        preview("Preview only. Click Point for directions.")
    end)
    nextStop=half(74,-200,"Next","Preview the next stop without changing TomTom.",function()
        following=false
        index=index+1
        preview("Preview only. Click Point for directions.")
    end)
    send=half(-74,-234,"Point","Send this stop to TomTom. No movement.",dispatch)
    local close=button(book,44-height,"Close","Return to Azeroth. Keep the route until reload or logout.",function() end)
    close:SetScript("OnClick",function() input:ClearFocus(); book:Hide() end)
    follow=half(74,-234,"Follow","Follow quest stops in TomTom, even with the book closed. Click Pause to stop. No movement.",function()
        following=not following
        if following then advance(true) else preview("Paused. Use Follow to resume.") end
    end)
    input:SetScript("OnTextChanged",function()
        reset()
        preview("Load to preview this route.")
    end)
    preview("Routes last until reload or logout.")
    return book
end

function AO.RoutePanel(panel,button,paste,height,launcher)
    local book
    local launch=button(panel,-184,"Route book","Paste a desktop route and point TomTom to one stop at a time.",function()
        book=book or openBook(panel,button,height,launcher)
        book:Show()
    end)
    for i,b in ipairs({paste,launch}) do
        b:SetSize(142,28)
        b:ClearAllPoints()
        b:SetPoint("TOP",i==1 and -74 or 74,-184)
    end
end
