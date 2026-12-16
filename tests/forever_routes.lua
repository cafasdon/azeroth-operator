do
    local start=assert(buttons[16])
    local parse=AO.ParseRouteBook
    local code="AR1;2;101,0,10000,Smith's (tools) #1: A+B/2 - E.F_;2,120,4500,Next;END"
    local rows=parse(code)
    assert(#rows==2 and rows[1].x==0 and rows[1].y==1 and rows[2].x==0.012)
    for i=1,#code-1 do assert(not parse(code:sub(1,i))) end
    local max=string.rep("999999,10000,10000,"..string.rep("X",60)..";",64)
    assert(#parse("AR1;64;"..max.."END")==64)
    assert(not parse("AR1;65;"..max.."1,0,0,Last;END"))
    for _,bad in ipairs({"AR1;0;END",code..";",code.."\n","AR1;1;2,3,4,Name;2,3,4,Extra;END",
        "AR1;2;2,3,4,Missing;END","AR2;1;2,3,4,Name;END",string.rep("X",6001)}) do
        assert(not parse(bad))
    end
    for _,part in ipairs({"0,1,2,A","1000000,1,2,A","1,10001,0,A","1,0,10001,A","1,1,-2,A",
        "1,1.2,2,A","1,2,3,","1,2,3,   ","1,2,3,|cffff0000","1,2,3,A\nB","1,2,3,A,B",
        "1,2,3,"..string.rep("A",61)}) do
        assert(not parse("AR1;1;"..part..";END"))
    end
    local old=AzerothOperatorExport
    local n=#labels
    assert(start.text=="Route book" and paste.w==142 and start.w==142)
    start:click()
    local load,clear,back,forward,point,hide=unpack(buttons,17)
    local title,coords,feedback=labels[n+3],labels[n+4],labels[n+5]
    local pins,arrows={},0
    assert(not point.enabled)
    planInput:SetText(code)
    load:click()
    assert(not back.enabled and forward.enabled and point.enabled)
    point:click()
    assert(feedback.text:find("Enable TomTom"))
    TomTom={AddWaypoint=function(_,map,x,y,opts)
        assert(not opts.persistent and not opts.crazy and opts.silent)
        pins[#pins+1]={map,x,y,opts.title}
        return {title="Old title",arrivaldistance=10}
    end,SetCrazyArrow=function(_,uid,distance,text)
        assert(distance==10 and text==pins[#pins][4])
        arrows=arrows+1
    end}
    forward:click()
    assert(#pins==0 and back.enabled and not forward.enabled and title.text=="Next")
    assert(coords.text:find("2/2") and coords.text:find("1.20, 45.00",1,true))
    combat=true
    back:click()
    point:click()
    assert(#pins==0 and title.text=="Next")
    combat=false
    hide:click()
    start:click()
    point:click()
    assert(arrows==1 and pins[1][1]==2 and pins[1][2]==0.012 and pins[1][3]==0.45)
    back:click()
    assert(#pins==1)
    point:click()
    assert(arrows==2 and pins[2][1]==101 and pins[2][2]==0 and pins[2][3]==1)
    TomTom.SetCrazyArrow=function() end -- A sticky corpse arrow can keep its target.
    point:click()
    assert(feedback.text=="Sent stop 1 to TomTom. Check the arrow." and arrows==2)
    TomTom.AddWaypoint=function() return nil end
    point:click()
    assert(feedback.text:find("did not confirm"))
    TomTom.AddWaypoint=function() error("Private error") end
    point:click()
    assert(feedback.text:find("unavailable") and not feedback.text:find("Private"))
    planInput:SetText("invalid")
    assert(not point.enabled)
    load:click()
    assert(not point.enabled and feedback.text:find("Invalid"))
    planInput:SetText(code)
    load:click()
    clear:click()
    assert(planInput:GetText()=="" and not point.enabled and not forward.enabled and not back.enabled)
    hide:click()
    assert(AzerothOperatorExport==old and #pins==3 and arrows==2)
    local follow,progress=buttons[23],labels[n+9]
    assert(follow.text=="Follow" and not follow.enabled)
    for _,bad in ipairs({"T0","T4294967296","T1+","T1+T1","I2:1+T1","M2:65","I2:0",
        "I2:1+I2:2","T1:2","I2","T1++T2","T1;2,3,4,M2:1"}) do
        assert(not parse("AR2;1;2,3,4,"..bad..",A;END"),bad)
    end
    assert(not parse("AR2;2;1,2,3,M5:2,A;1,2,3,M5:1,B;END"))
    local sent={}
    TomTom.AddWaypoint=function(_,map) return {map=map} end
    TomTom.SetCrazyArrow=function(_,uid) sent[#sent+1]=uid.map end
    start:click()
    planInput:SetText("AR2;3;11,1,2,T1+T2,First;22,3,4,T3,Second;33,5,6,T4,Third;END")
    load:click()
    assert(follow.enabled and #sent==0)
    follow:click()
    assert(#sent==1 and sent[1]==11 and follow.text=="Pause" and progress.text=="Route 1/3")
    hide:click()
    local function turn(id) events.QUEST_TURNED_IN(nil,"QUEST_TURNED_IN",id) end
    turn(42); turn(1); turn(1)
    assert(#sent==1)
    combat=true
    turn(2); fire("QUEST_LOG_UPDATE")
    assert(#sent==1)
    combat=false
    fire("PLAYER_REGEN_ENABLED")
    assert(#sent==2 and sent[2]==22 and progress.text=="Route 2/3")
    start:click()
    follow:click()
    turn(3)
    assert(#sent==2 and follow.text=="Follow" and progress.text=="")
    follow:click()
    assert(#sent==3 and sent[3]==33)
    turn(4)
    assert(follow.text=="Follow" and feedback.text:find("No more") and #sent==3)
    local oldAPI=C_QuestLog
    local objectives={
        [8]={{type="item",finished=true},{type="item",finished=false}},
        [9]={{type="monster",finished=true}},
        [10]={{type="monster",finished=false}},
    }
    C_QuestLog={IsOnQuest=function() return true end,IsFailed=function() return false end,
        GetQuestObjectives=function(id) return objectives[id] end,
        GetNumQuestObjectives=function(id) return #objectives[id] end}
    planInput:SetText("AR2;3;44,1,2,I8:2+M9:1,First;55,3,4,I8:2,Second;66,5,6,M10:1,Third;END")
    load:click(); follow:click()
    assert(#sent==4 and sent[4]==44 and labels[n+8].text:find("Needs all counters"))
    objectives[8][2]=nil
    fire("QUEST_LOG_UPDATE")
    objectives[8][2]={type="item",finished=true}
    objectives[9][1].finished=false
    fire("QUEST_LOG_UPDATE")
    objectives[9][1].finished=true
    C_QuestLog.IsFailed=function() return true end
    fire("QUEST_LOG_UPDATE")
    C_QuestLog.IsFailed=function() return false end
    C_QuestLog.IsOnQuest=function() return false end
    fire("QUEST_LOG_UPDATE")
    C_QuestLog.IsOnQuest=function() error("unavailable") end
    fire("QUEST_LOG_UPDATE")
    assert(#sent==4)
    C_QuestLog.IsOnQuest=function() return true end
    fire("QUEST_LOG_UPDATE"); fire("QUEST_LOG_UPDATE")
    assert(#sent==5 and sent[5]==66)
    back:click()
    assert(follow.text=="Follow")
    fire("QUEST_LOG_UPDATE")
    assert(#sent==5)
    TomTom.AddWaypoint=function() return nil end
    follow:click()
    assert(follow.text=="Follow" and feedback.text:find("did not confirm"))
    clear:click()
    assert(not events.QUEST_TURNED_IN and not follow.enabled)
    hide:click()
    C_QuestLog=oldAPI
end
