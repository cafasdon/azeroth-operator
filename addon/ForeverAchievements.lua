-- A local view of the client's tracked list. Never import or save guide state.
local _, AO = ...
if AO.family~="forever" or AO.variant~="live" or AO.interface~=16001 then return end

local function visible(v)
    return not issecretvalue or not issecretvalue(v)
end

local function uint(n,limit)
    return visible(n) and type(n)=="number" and n>=0 and n<=limit and n%1==0
end

local function plain(text,fallback)
    if not visible(text) or type(text)~="string" or not text:find("%S") then return fallback end
    return (text:gsub("[|%c]"," "))
end

-- Supplement the strict count-only export without saving contributor names.
function AO.AchievementLabels(tracker)
    if not tracker or InCombatLockdown() then return end
    local labels,n={},0
    local function read(id,index,c)
        local name,kind,done,_,_,_,_,asset,_,key=GetAchievementCriteriaInfo(id,index)
        if issecretvalue then
            for _,v in pairs({name,kind,done,asset,key}) do assert(not issecretvalue(v)) end
        end
        if done~=false or key~=c.criterion_id or type(name)~="string" or #name>256
            or not name:find("%S") or name:find("[|%c]") then return end
        local row={id=key,name=name}
        if uint(kind,65535) and uint(asset,4294967295) and asset>0 then
            row.kind,row.asset=kind,asset
        end
        return row
    end
    for id,a in pairs(tracker.entries) do
        for index,c in pairs(a.criteria) do
            if not c.completed and c.criterion_id then
                local ok,row=pcall(read,tonumber(id),tonumber(index),c)
                if ok and row then
                    labels[id..":"..index]=row
                    n=n+1
                    if n==128 then return labels end
                end
            end
        end
    end
    if n>0 then return labels end
end

local function tracked()
    local kind=Enum.ContentTrackingType.Achievement
    assert(kind~=nil)
    local ids=C_ContentTracking.GetTrackedIDs(kind)
    assert(visible(ids) and type(ids)=="table" and #ids<=32)
    local seen,count={},0
    for index,id in pairs(ids) do
        assert(uint(index,#ids) and index>0 and uint(id,4294967295) and id>0 and not seen[id])
        seen[id],count=true,count+1
    end
    assert(count==#ids)
    return ids
end

local function objectives(id)
    local ok,count=pcall(GetAchievementNumCriteria,id)
    if not ok or not uint(count,128) then return {"Criteria unavailable."} end
    if count==0 then return {"No separate criteria listed."} end
    local rows={}
    for i=1,count do
        local read,text,_,done,quantity,required=pcall(GetAchievementCriteriaInfo,id,i)
        local doneKnown=read and visible(done)
        if not doneKnown or done~=true then
            local title=read and plain(text) or nil
            title=title or ("Criterion "..i.." (name unavailable)")
            if not doneKnown or done~=false then
                rows[#rows+1]=title.." - status unknown"
            elseif uint(quantity,4294967295) and uint(required,4294967295) and quantity<required then
                rows[#rows+1]=title.." - "..quantity.."/"..required.." ("..(required-quantity).." left)"
            else
                rows[#rows+1]=title.." - incomplete, amount unknown"
            end
        end
    end
    if #rows==0 then return {"No unfinished criteria reported."} end
    return rows
end

local function status(value,yes,no)
    if not visible(value) then return "unknown" end
    if value==true then return yes end
    if value==false then return no end
    return "unknown"
end

local function details(id)
    local ok,actual,name,_,done,_,_,_,desc,_,_,_,guild,earned=pcall(GetAchievementInfo,id)
    if not ok or not visible(actual) or actual~=id then return "Achievement #"..id, "Details unavailable.", {} end
    local title=plain(name,"Achievement #"..id)
    local summary=plain(desc,"Description unavailable.")
    summary=summary.."\nAchievement: "..status(done,"complete","incomplete")
    if visible(guild) and guild==false then
        summary=summary.."   Character credit: "..status(earned,"yes","no")
    elseif visible(guild) and guild==true then
        summary=summary.." (guild)"
    end
    return title,summary,objectives(id)
end

function AO.AchievementPanel(panel,button,y)
    local selected,page,guide
    local perPage=5
    local function readPage(advance)
        local ids=tracked()
        if #ids==0 then
            selected,page=nil,nil
            return "Achievement guide","Track an achievement in the game, then click here."
        end
        local index=1
        for i,id in ipairs(ids) do if id==selected then index=i end end
        local title,summary,rows=details(ids[index])
        local pages=math.max(1,math.ceil(#rows/perPage))
        local n=1
        if selected==ids[index] then
            n=math.min(page,pages)
            if advance then
                if n<pages then n=n+1
                else
                    index=index%#ids+1
                    n=1
                    title,summary,rows=details(ids[index])
                    pages=math.max(1,math.ceil(#rows/perPage))
                end
            end
        end
        selected,page=ids[index],n
        local header=("Tracked %d/%d   Page %d/%d"):format(index,#ids,n,pages)
        local lines={summary}
        for i=(n-1)*perPage+1,math.min(n*perPage,#rows) do lines[#lines+1]=rows[i] end
        lines[#lines+1]=n<pages and "Click for more criteria." or
            (#ids>1 and "Click for the next achievement." or "Click to start again.")
        return header,title.."\n"..table.concat(lines,"\n")
    end
    local function display(advance)
        if not GameTooltip then return "Achievement tooltip unavailable." end
        local header,body="Achievement guide","Click to review tracked achievements and unfinished criteria."
        if InCombatLockdown() then
            body="Available outside combat."
        elseif advance or selected then
            local ok,title,text=pcall(readPage,advance)
            if ok then header,body=title,text
            else
                selected,page=nil,nil
                body="Tracked achievements unavailable. Click to retry."
            end
        end
        GameTooltip:SetOwner(guide,"ANCHOR_RIGHT")
        GameTooltip:SetText(header)
        GameTooltip:AddLine(body,1,1,1,true)
        GameTooltip:Show()
        return selected and header or body
    end
    guide=button(panel,y or -396,"Achievement guide","Review tracked achievements.",function() return display(true) end)
    guide:SetScript("OnEnter",function() display(false) end)
end
