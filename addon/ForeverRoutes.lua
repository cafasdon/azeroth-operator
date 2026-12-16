-- Ordered desktop routes live only in the menu. No SavedVariables or commands.
local _, AO = ...
if AO.family~="forever" or AO.variant~="live" or AO.interface~=16001 then return end

function AO.ParseRouteBook(text)
    if type(text)~="string" or #text>6000 then return end
    local count,pos=text:match("^AR1;([1-9]%d?);()")
    count=tonumber(count)
    if not count or count>64 then return end
    local rows={}
    for i=1,count do
        local stop=text:find(";",pos,true)
        if not stop or stop-pos>79 then return end
        local map,x,y,label=text:sub(pos,stop-1):match("^(%d+),(%d+),(%d+),([A-Za-z0-9 ._#'():+/%-]+)$")
        if not map or #map>6 or #x>5 or #y>5 or #label>60 or not label:find("%S") then return end
        map,x,y=tonumber(map),tonumber(x),tonumber(y)
        if map<1 or x>10000 or y>10000 then return end
        rows[i]={map=map,x=x/10000,y=y/10000,label=label}
        pos=stop+1
    end
    if text:sub(pos)=="END" then return rows end
end

local function point(row,index,count)
    if not TomTom or type(TomTom.AddWaypoint)~="function" then return "Enable TomTom for directions." end
    local title=("AO %d/%d - %s"):format(index,count,row.label)
    local uid=TomTom:AddWaypoint(row.map,row.x,row.y,
        {title=title,from="Azeroth Operator",persistent=false,crazy=false,silent=true})
    if not uid then return "TomTom did not confirm a pin." end
    if type(TomTom.SetCrazyArrow)=="function" then
        TomTom:SetCrazyArrow(uid,uid.arrivaldistance,title)
        return "Sent stop "..index.." to TomTom. Check the arrow."
    end
    return "Pin added. TomTom arrow unavailable."
end

local function openBook(panel,button,height)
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
    input:SetMaxLetters(6001)
    input:SetScript("OnEscapePressed",function(self) self:ClearFocus() end)
    local title=line(-122,"GameFontNormal","")
    local coords=line(-178,"GameFontHighlightSmall","")
    local feedback=line(-272,"GameFontHighlightSmall","")
    line(-310,"GameFontNormal","Coming up")
    local upcoming=line(-334,"GameFontHighlightSmall","")
    line(78-height,"GameFontHighlightSmall","Point requests directions. Clear leaves existing pins on the map.")
    local rows,index,back,nextStop,send
    local function preview(message)
        local row=rows and rows[index]
        title:SetText(row and row.label or "No route loaded")
        coords:SetText(row and ("%d/%d   Map %d   %.2f, %.2f"):format(index,#rows,row.map,row.x*100,row.y*100) or "")
        back:SetEnabled(row~=nil and index>1)
        nextStop:SetEnabled(row~=nil and index<#rows)
        send:SetEnabled(row~=nil)
        feedback:SetText(message)
        local lines={}
        if row then
            for i=index+1,math.min(index+2,#rows) do
                lines[#lines+1]=i..". "..rows[i].label
            end
        end
        upcoming:SetText(#lines>0 and table.concat(lines,"\n\n") or (row and "Last stop" or "No stops"))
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
        rows,index=AO.ParseRouteBook(input:GetText()),1
        preview(rows and "Use Point to select this stop in TomTom." or "Invalid route. Copy the entire route code again.")
    end)
    half(74,-86,"Clear","Forget the route. Existing TomTom pins stay on the map.",function()
        input:ClearFocus()
        input:SetText("")
        rows=nil
        preview("Route cleared.")
    end)
    back=half(-74,-200,"Back","Preview the previous stop without changing TomTom.",function()
        index=index-1
        preview("Preview only. Click Point for directions.")
    end)
    nextStop=half(74,-200,"Next","Preview the next stop without changing TomTom.",function()
        index=index+1
        preview("Preview only. Click Point for directions.")
    end)
    send=button(book,-234,"Point","Send this stop to TomTom. No movement.",function()
        local ok,message=pcall(point,rows[index],index,#rows)
        feedback:SetText(ok and message or "TomTom unavailable. Check the map and retry.")
    end)
    local close=button(book,44-height,"Close","Return to Azeroth. Keep the route until reload or logout.",function() end)
    close:SetScript("OnClick",function() input:ClearFocus(); book:Hide() end)
    input:SetScript("OnTextChanged",function()
        rows=nil
        preview("Load to preview this route.")
    end)
    preview("Routes last until reload or logout.")
    return book
end

function AO.RoutePanel(panel,button,paste,height)
    local book
    local launch=button(panel,-184,"Route book","Paste a desktop route and point TomTom to one stop at a time.",function()
        book=book or openBook(panel,button,height)
        book:Show()
    end)
    for i,b in ipairs({paste,launch}) do
        b:SetSize(142,28)
        b:ClearAllPoints()
        b:SetPoint("TOP",i==1 and -74 or 74,-184)
    end
end
