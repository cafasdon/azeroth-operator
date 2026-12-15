-- Continue the real menu fixture. The guide must never modify a saved snapshot.
local guide=assert(buttons[12])
assert(guide.text=="Achievement guide")
local saved=AzerothOperatorExport
local function shows(s)
    assert(GameTooltip.shown and GameTooltip.hint:find(s,1,true),GameTooltip.hint)
end
guide.scripts.OnEnter(guide)
shows("Click to review")
guide:click()
shows("unavailable")
local ids,lookups={},0
Enum={ContentTrackingType={Achievement=7}}
C_ContentTracking={GetTrackedIDs=function(kind)
    assert(kind==7)
    lookups=lookups+1
    return ids
end}
guide:click()
shows("Track an achievement")
ids={101,102}
function GetAchievementInfo(id)
    if id==101 then
        return id,"Explorer",5,false,nil,nil,nil,"Visit the islands.",0,0,"",false,false
    end
    return id,"Collector",10,true,1,1,2025,"Find the relic.",0,0,"",false,false,"Private character"
end
function GetAchievementNumCriteria(id) return id==101 and 8 or 0 end
function GetAchievementCriteriaInfo(id,i)
    assert(id==101)
    if i==1 then return "Already visited",0,true,2,2 end
    if i==2 then return "North",0,false,2,5,"Private contributor" end
    if i==3 then return "South",0,false,2,2 end
    if i==4 then return "East",0,nil,1,3 end
    if i==5 then return "West",0,false,nil,5 end
    if i==6 then error("Private error") end
    if i==7 then return "Seventh|island",0,false,0,1 end
    return "",0,false,1,3
end
guide:click()
assert(GameTooltip.text=="Tracked 1/2   Page 1/2")
shows("Explorer")
shows("Visit the islands.")
shows("North - 2/5 (3 left)")
shows("South - incomplete, amount unknown")
shows("East - status unknown")
shows("West - incomplete, amount unknown")
shows("Criterion 6 (name unavailable) - status unknown")
assert(not GameTooltip.hint:find("Already visited") and not GameTooltip.hint:find("Private"))
guide:click()
assert(GameTooltip.text=="Tracked 1/2   Page 2/2")
shows("Seventh island")
shows("Criterion 8 (name unavailable) - 1/3")
guide.scripts.OnLeave()
assert(not GameTooltip.shown)
guide.scripts.OnEnter(guide)
shows("Seventh island")
guide:click()
shows("Collector")
shows("Achievement: complete   Character credit: no")
shows("No separate criteria")
assert(not GameTooltip.hint:find("Private"))
local before=lookups
combat=true
guide.scripts.OnEnter(guide)
shows("outside combat")
guide:click()
assert(lookups==before)
combat=false
ids={101}
guide:click()
shows("Explorer")
function GetAchievementNumCriteria() return nil end
guide.scripts.OnEnter(guide)
shows("Criteria unavailable")
function GetAchievementInfo() return 102,"Wrong achievement" end
guide:click()
shows("Details unavailable")
assert(not GameTooltip.hint:find("Wrong"))
ids={101,101}
guide:click()
shows("Tracked achievements unavailable")
assert(AzerothOperatorExport==saved and effects==2 and not next(events) and #timers==0)
