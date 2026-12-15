local AO={family="forever"}
assert(loadfile("addon/Collectors.lua"))("AzerothOperator",AO)
local calls,combat=0,false
InCombatLockdown=function() return combat end
C_QuestLog={
    GetNumQuestLogEntries=function() return 2 end,
    GetInfo=function(i) return {isHeader=false,questID=i,title="Quest "..i} end,
    ReadyForTurnIn=function() return true end,IsFailed=function() return false end
}
AO.collectors.player_map_position=function() return {map_id=1440,x=.21,y=.43} end
local spawns={[1]={[331]={{79,50}}},[2]={[331]={{20,42,0}}}}
LibQuestieDB={
    RequireContract=function(n) return n==1 end,
    ModeIndicator={GetStatus=function() return {mode="source",expansion="Forever",contractVersion=4} end},
    Quest={Exists=function() return true end,Get=function(id,k) if k=="finishedBy" then return {{id},{}} end end},
    Npc={Exists=function() return true end,Get=function(id,k) assert(k=="spawns");return spawns[id] end}
}
local zones={GetUiMapIdByAreaId=function(_,id) assert(id==331);return 1440 end,GetAreaIdByUiMapId=function() return 331 end}
QuestieLoader={ImportModule=function(_,key) assert(key=="ZoneDB");return zones end}
assert(AO.NextTurnIn():find("Enable TomTom"))
local uid,arrows={arrivaldistance=10,title="AO - Quest 2"},0
TomTom={AddWaypoint=function(_,m,x,y,opts)
    assert(m==1440 and x==.2 and y==.42 and opts.crazy==false and opts.persistent==false)
    calls=calls+1;return uid
end,SetCrazyArrow=function(_,target,dist,title)
    assert(target==uid and dist==10 and title==uid.title)
    arrows=arrows+1
end}
assert(AO.NextTurnIn()=="TomTom: Quest 2" and calls==1)
assert(AO.NextTurnIn()=="TomTom: Quest 2" and arrows==2)
combat=true
assert(AO.NextTurnIn():find("combat") and calls==2)
combat=false
zones.GetAreaIdByUiMapId=function() return 888 end
assert(AO.NextTurnIn():find("No single") and calls==2)
zones.GetAreaIdByUiMapId=function() return 331 end
spawns[1][331][2]={21,40}
spawns[2][331][1][3]=1
assert(AO.NextTurnIn():find("No single") and calls==2)
C_QuestLog.IsFailed=function() return true end
assert(AO.NextTurnIn():find("No ready") and calls==2)
C_QuestLog.ReadyForTurnIn=nil
assert(AO.NextTurnIn():find("unavailable") and calls==2)
print("One manual transient waypoint, no combat or ambiguous pins")
