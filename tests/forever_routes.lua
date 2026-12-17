do
    local start=assert(buttons[17])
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
    local n,offset=#labels,#buttons
    assert(start.text=="Route book" and paste.w==142 and start.w==142)
    start:click()
    assert(lastBook and lastBook.template=="PortraitFrameTemplate" and lastBook.nativeTitle=="Route book")
    assert(lastBook.parent==UIParent and lastBook.strata=="DIALOG" and lastBook.portraitAsset=="Interface\\Icons\\INV_Misc_Book_11")
    assert(lastPill and lastPill.point=="TOPRIGHT" and lastPill.clamped==true and not lastPill.shown)
    local hasBookSpecial=false
    for _,s in ipairs(UISpecialFrames) do if s=="AzerothOperatorRouteBook" then hasBookSpecial=true end end
    assert(hasBookSpecial)
    -- Right-edge flip when panel sits near the right side of the screen.
    panel.GetRight=function() return 1850 end
    lastBook:Hide(); lastBook:Show()
    assert(lastBook.point=="TOPRIGHT" and lastBook.relPt=="TOPLEFT" and lastBook.x==-8)
    panel.GetRight=nil
    lastBook:Hide(); lastBook:Show()
    assert(lastBook.point=="TOPLEFT" and lastBook.relPt=="TOPRIGHT" and lastBook.x==8)
    local load,clear,back,forward,point,hide=unpack(buttons,offset+1)
    local title,coords,feedback=labels[n+3],labels[n+4],labels[n+5]
    local pins,arrows={},0
    assert(not point.enabled)
    planInput:SetText(code)
    load:click()
    assert(not back.enabled and forward.enabled and point.enabled)
    do
        local mapButton=buttons[offset+9]
        local oldMap,oldStub,oldOM,oldPanel=C_Map,LibStub,OpenMapAPI,panel
        local placed,removed,opened,centred={},0
        local library={
            AddWorldMapIconMap=function(_,ref,marker,map,x,y,level)
                placed[#placed+1]={map,x,y,level,marker.number.text,marker}
                return nil
            end,
            RemoveAllWorldMapIcons=function() removed=removed+1 end
        }
        LibStub=function(key) assert(key=="HereBeDragons-Pins-2.0");return library end
        C_Map={OpenWorldMap=function(id) opened=id end}
        OpenMapAPI={major=1,IsStitched=function() return true end,
            WorldFromMap=function(id,x,y) assert(id==101 and x==0 and y==1);return .2,.3 end,
            ShowWorld=function(u,v) centred=u==.2 and v==.3 end}
        combat=true;mapButton:click();combat=false
        assert(not opened)
        mapButton:click()
        assert(opened==101 and centred and #placed==2 and placed[2][2]==.012 and placed[2][5]=="2")
        assert(placed[1][6].plate.w==22 and placed[1][6].plate.h==22 and placed[1][6].masks and #placed[1][6].masks==1)
        assert(placed[1][6].ring and placed[1][6].ring.texture=="Interface\\Minimap\\MiniMap-TrackingBorder")
        assert(placed[1][6].ring.w==31 and placed[1][6].ring.h==31)
        start:click()
        forward:click()
        assert(placed[1][6].plate.red==0.12 and placed[2][6].plate.red==0.78)
        clear:click()
        assert(removed==1 and not mapButton.enabled)
        planInput:SetText(code);load:click()
        library.AddWorldMapIconMap=function() return false end
        mapButton:click()
        assert(removed==2 and feedback.text:find("without pins"))
        OpenMapAPI=nil;LibStub=nil
        mapButton:click()
        assert(feedback.text:find("without pins"))
        start:click()
        C_Map,LibStub,OpenMapAPI,panel=oldMap,oldStub,oldOM,oldPanel
    end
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
    local follow,progress=buttons[offset+7],labels[n+9]
    assert(follow.text=="Follow" and not follow.enabled)
    do
        local timer,stub,tom,secret=C_Timer,LibStub,TomTom,issecretvalue
        local queue,arrows,clears={},{},{}
        local x,y,map,nilDist=.0,.2,11,false
        C_Timer={After=function(seconds,fn) assert(seconds==0.3);queue[#queue+1]=fn end}
        local function tick() table.remove(queue,1)() end
        local hbd={
            GetPlayerZonePosition=function() return x,y,map end,
            GetZoneDistance=function(_,a,u,v,b,s,t)
                if nilDist then return nil end
                assert(a==b and a==11)
                return math.sqrt((u-s)^2+(v-t)^2)*1000
            end,
        }
        LibStub=function(name) assert(name=="HereBeDragons-2.0");return hbd end
        TomTom={AddWaypoint=function(_,m,u,v,opts)
            assert((opts.arrivaldistance==8 or opts.arrivaldistance==10) and (opts.cleardistance==opts.arrivaldistance or opts.cleardistance==0))
            clears[#clears+1]=opts.cleardistance
            return {u=u,arrivaldistance=10}
        end,SetCrazyArrow=function(_,uid,radius) assert(radius==8 or radius==10);arrows[#arrows+1]=uid.u end}
        start:click()
        planInput:SetText("AR1;3;11,1000,2000,A;11,1050,2000,B;11,8000,2000,C;END")
        load:click()
        assert(follow.enabled and #arrows==0)
        follow:click()
        assert(follow.text=="Pause" and arrows[1]==.1 and clears[1]==8)
        follow:click();follow:click()
        assert(#queue==2 and #arrows==2)
        tick()
        assert(#queue==1 and #arrows==2)
        hide:click()
        combat=true;tick();combat=false
        map=12;tick();map=11
        issecretvalue=function(v) return v==x end
        tick();issecretvalue=secret
        nilDist=true;x=.1;tick();nilDist=false
        assert(follow.text=="Pause" and #arrows==2 and #queue==1)
        x=.11;tick()
        assert(#arrows==2)
        x=.1;tick();tick()
        assert(#arrows==3 and arrows[3]==.105 and clears[3]==0 and progress.text=="Route 2/3")
        x=.105;tick()
        assert(#arrows==4 and arrows[4]==.8 and clears[4]==8)
        x=.8;tick()
        assert(#queue==0 and follow.text=="Follow" and feedback.text:find("End of route"))
        -- Perimeter arrival (2.5 yd from Stop A, motionless) must NOT auto-consume Stop B (5 yd from A).
        start:click()
        planInput:SetText("AR1;3;11,1000,2000,A;11,1050,2000,B;11,8000,2000,C;END")
        load:click()
        x=.0;follow:click()
        assert(arrows[#arrows]==.1 and clears[#clears]==8)
        x=.0975;tick();tick()
        assert(arrows[#arrows]==.105 and clears[#clears]==0 and progress.text=="Route 2/3")
        local mountedSave=IsMounted
        IsMounted=function() return true end
        x=.791;tick()
        assert(arrows[#arrows]==.105)
        x=.105;tick()
        assert(arrows[#arrows]==.8 and clears[#clears]==10)
        x=.791;tick()
        assert(#queue==0 and follow.text=="Follow" and feedback.text:find("End of route"))
        IsMounted=mountedSave
        -- Epic-mounted rider passing Stop A right onto Stop B (4 yd apart) must not strand.
        start:click()
        planInput:SetText("AR1;3;11,1000,2000,A;11,1040,2000,B;11,8000,2000,C;END")
        load:click()
        x=.0;follow:click()
        local baseIdx=#arrows
        assert(arrows[baseIdx]==.1 and clears[baseIdx]==8)
        x=.104;tick()
        assert(arrows[baseIdx+1]==.104 and clears[baseIdx+1]==0)
        tick()
        assert(arrows[baseIdx+2]==.8 and clears[baseIdx+2]==8)
        x=.8;tick()
        assert(#queue==0 and follow.text=="Follow" and feedback.text:find("End of route"))
        back:click();follow:click();forward:click();tick()
        assert(#queue==0 and #arrows==baseIdx+3)
        follow:click();route:click();tick()
        assert(#queue==0 and follow.text=="Follow" and feedback.text:find("Paused"))
        follow:click()
        local savedTimer=C_Timer
        C_Timer=nil;x=.2;tick();C_Timer=savedTimer
        assert(#queue==0 and follow.text=="Follow" and feedback.text:find("unavailable"))
        follow:click();clear:click();tick()
        assert(#queue==0 and not follow.enabled)
        planInput:SetText(code);load:click()
        local beforeArrows=#arrows
        LibStub=function() return nil end
        follow:click()
        assert(#queue==0 and #arrows==beforeArrows and follow.text=="Follow" and feedback.text:find("unavailable"))
        LibStub=nil;follow:click()
        assert(#queue==0 and #arrows==beforeArrows and feedback.text:find("unavailable"))
        C_Timer,LibStub,TomTom,issecretvalue=timer,stub,tom,secret
        clear:click();hide:click()
    end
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
    for _,bad in ipairs({"T8","M8:1:2","M8:2:0","M8:2:10000000","I8:2:6+I8:2:6"}) do
        assert(not parse("AR4;1;1,2,3,"..bad..",Test;END"),bad)
    end
    assert(not parse("AR2;1;1,2,3,M8:2:6,Test;END"))
    objectives[8]={{type="monster",numRequired=12,numFulfilled=3,finished=false},
        {type="monster",numRequired=6,numFulfilled=5,finished=false}}
    TomTom.AddWaypoint=function(_,map) return {map=map} end
    planInput:SetText("AR4;2;44,1,2,M8:2:6,Egg;55,1,2,M8:2:12,Spider;END")
    load:click(); follow:click()
    assert(sent[6]==44 and #sent==6)
    objectives[8][2].finished=true
    fire("QUEST_LOG_UPDATE")
    objectives[8][2].numFulfilled=6
    objectives[8][1].numRequired=6
    fire("QUEST_LOG_UPDATE")
    objectives[8][1].numRequired=nil
    fire("QUEST_LOG_UPDATE")
    assert(#sent==6)
    objectives[8][1].numRequired=12
    fire("QUEST_LOG_UPDATE")
    assert(sent[7]==55 and #sent==7)
    objectives[8][1].finished=true
    objectives[8][1].numFulfilled=12
    fire("QUEST_LOG_UPDATE")
    assert(follow.text=="Follow" and feedback.text:find("No more"))
    clear:click()
    sent[6],sent[7]=nil,nil
    do
        local search=assert(io.open("search.txt","rb"))
        planInput:SetText(search:read("*a"))
        search:close()
        local another=buttons[offset+8]
        objectives[8][2].finished=false
        objectives[8][2].numFulfilled=1
        objectives[8][1].finished=false
        objectives[8][1].numFulfilled=0
        load:click()
        assert(not another.shown)
        follow:click()
        assert(another.shown and another.text=="Try next spot" and sent[6]==44)
        combat=true; another:click(); combat=false
        assert(#sent==6)
        another:click()
        assert(sent[7]==44 and follow.text=="Pause" and progress.text=="Route 2/5")
        assert(coords.text:find("3.00, 4.00",1,true))
        objectives[8][2].finished=true
        objectives[8][2].numFulfilled=6
        fire("QUEST_LOG_UPDATE")
        assert(#sent==8 and sent[8]==55 and progress.text=="Route 4/5")
        another:click()
        assert(#sent==9 and sent[9]==55 and not another.shown)
        objectives[8][1].finished=true
        objectives[8][1].numFulfilled=12
        fire("QUEST_LOG_UPDATE")
        assert(follow.text=="Follow" and #sent==9)
        objectives[8][2].finished=false
        objectives[8][2].numFulfilled=1
        load:click(); follow:click()
        C_QuestLog.IsFailed=function() return true end
        another:click()
        assert(#sent==10 and follow.text=="Follow" and feedback.text:find("Paused"))
        C_QuestLog.IsFailed=function() return false end
        C_QuestLog.IsOnQuest=function() return false end
        follow:click()
        assert(#sent==10 and follow.text=="Follow" and not another.shown)
        C_QuestLog.IsOnQuest=function() return true end
        clear:click()
        for i=10,6,-1 do sent[i]=nil end
    end
    hide:click()
    C_QuestLog=oldAPI

    for _,bad in ipairs({"B0:2","B1:0","B1:10000000","B1:1+B1:1","H1:2","H1:1+B2:2","T1","B22:2+"}) do
        assert(not parse("AR3;1;1,2,3,"..bad..",One;END"),bad)
    end
    assert(not parse("AR3;2;1,2,3,B1:1,A;1,2,3,B1:2,B;END"))
    assert(not parse("AR3;2;1,2,3,B1:1,A;1,2,3,H2:1,B;END"))
    local savedBags,savedInfo,savedWorn=C_Container,C_Item.GetItemInfo,GetInventoryItemID
    local stacks={[0]={{itemID=1,stackCount=2},{itemID=2,stackCount=1}},
                  [1]={{itemID=1,stackCount=4}},[-1]={{itemID=1,stackCount=10}}}
    C_Container={
        GetContainerNumSlots=function(bag) return #(stacks[bag] or {}) end,
        GetContainerItemInfo=function(bag,slot) return stacks[bag][slot] end,
    }
    local worn=1
    C_Container.ContainerIDToInventoryID=function(bag) return 19+bag end
    GetInventoryItemID=function(_,slot)
        if slot==5 then return worn elseif slot==20 then return 4240 end
    end
    C_Item.GetItemInfo=function(id) if id==1 then return "Silk" end end
    sent={}
    TomTom.AddWaypoint=function(_,map) return {map=map} end
    start:click()
    planInput:SetText("AR3;3;77,1,2,B1:7+B2:1,Silk;88,1,2,B3:2,Thread;99,1,2,B4:1,Oil;END")
    load:click()
    local list=labels[n+7]
    assert(list.text=="6/7  Silk" and follow.enabled and not events.QUEST_LOG_UPDATE)
    follow:click()
    assert(#sent==1 and sent[1]==77)
    stacks[0][1].stackCount=3
    stacks[0][1].isLocked=true
    fire("BAG_UPDATE_DELAYED")
    assert(#sent==1 and list.text:find("?/7",1,true))
    stacks[0][1].isLocked=false
    stacks[0][2]=nil
    fire("BAG_UPDATE_DELAYED")
    assert(#sent==1 and list.text=="0/1  #2")
    stacks[0][2]={itemID=2,stackCount=1}
    fire("BAG_UPDATE_DELAYED")
    assert(#sent==2 and sent[2]==88 and list.text=="0/2  #3")
    hide:click()
    combat=true
    stacks[1][2]={itemID=3,stackCount=2}
    fire("BAG_UPDATE_DELAYED")
    assert(#sent==2)
    combat=false
    fire("PLAYER_REGEN_ENABLED")
    assert(#sent==3 and sent[3]==99)
    start:click()
    planInput:SetText("AR3;2;11,1,2,H1:1+H4240:1,One;22,1,2,H7:1,Seven;END")
    load:click()
    stacks={}
    follow:click()
    assert(#sent==4 and sent[4]==22 and list.text=="0/1  #7")
    worn=7
    fire("PLAYER_EQUIPMENT_CHANGED")
    assert(#sent==4 and follow.text=="Follow" and feedback.text:find("No more"))
    planInput:SetText("AR3;1;1,1,1,B4240:1,Bag;END")
    load:click()
    assert(list.text=="0/1  #4240")
    planInput:SetText("AR3;1;1,1,1,B1:1+B2:1+B3:1+B4:1,Market;END")
    load:click()
    local more=buttons[offset+8]
    assert(more.shown and list.text:find("Silk"))
    more:click()
    assert(list.text=="0/1  #4")
    clear:click()
    assert(not more.shown and not events.BAG_UPDATE_DELAYED)
    for _,bad in ipairs({"AC1;1;H1:1;END","AC1;2;B1:1;END","AC1;1;B1:0;END","AC1;2;B1:1+B1:5;END",
        "AC1;1;B1:1;END;","AC1;1;B1:1+;END","AC1;1;B1:1;END|c"}) do assert(not parse(bad)) end
    local many={}
    for i=1,257 do many[i]="B"..i..":1" end
    assert(not parse("AC1;257;"..table.concat(many,"+")..";END"))
    many[257]=nil
    assert(#parse("AC1;256;"..table.concat(many,"+")..";END")[1].checks==256)
    stacks={[0]={{itemID=1,stackCount=3}},[-1]={{itemID=1,stackCount=20}}}
    planInput:SetText("AC1;2;B1:5+B2:1;END")
    for _,event in ipairs({"BAG_UPDATE_DELAYED","PLAYER_REGEN_ENABLED"}) do
        rejectedEvent=event
        load:click()
        assert(not follow.enabled and not next(events) and progress.text=="")
        assert(feedback.text:find("Live updates unavailable"))
    end
    rejectedEvent=nil
    load:click()
    assert(point.enabled and point.text=="Shop list" and follow.text=="Watch" and list.text:find("3/5  Silk",1,true))
    do
        local savedFrame,savedMerchant=MerchantFrame,C_MerchantFrame
        local savedNum,savedID=GetMerchantNumItems,GetMerchantItemID
        local savedFree=C_Container.GetContainerNumFreeSlots
        C_Container.GetContainerNumFreeSlots=function() return 0 end
        stacks[0][1].isLocked=false
        MerchantFrame={IsVisible=function() return true end,selectedTab=1}
        local prices={{1,7,1,-1},{1,12,2,-1},{2,1,1,1},{2,0,1,-1,true}}
        GetMerchantNumItems=function() return #prices end
        GetMerchantItemID=function(i) return prices[i][1] end
        C_MerchantFrame={GetItemInfo=function(i)
            local p=prices[i]
            return {price=p[2],stackCount=p[3],numAvailable=p[4],hasExtendedCost=p[5] or false}
        end}
        point.scripts.OnEnter(point)
        assert(GameTooltip.text:find("0g 0s 12c") and GameTooltip.hint:find("Slot 2: 1 x 2"))
        assert(GameTooltip.hint:find("Priced 1 of 2") and #sent==4)
        fire("MERCHANT_UPDATE")
        assert(not GameTooltip.shown)
        stacks[0][1].stackCount=2
        point:click()
        assert(GameTooltip.text:find("0g 0s 19c") and GameTooltip.hint:find("Slot 1: 1 x 1 / Slot 2: 1 x 2"))
        stacks[0][1].stackCount=3
        planInput:SetText("AC1;2;B1:1004+B2:1;END")
        load:click()
        point.scripts.OnEnter(point)
        assert(GameTooltip.hint:find("Above 1,000-unit quote limit: 1",1,true))
        assert(not GameTooltip.hint:find("No matching") and GameTooltip.text:find("No subtotal"))
        prices[3][4]=-1
        point:click()
        assert(GameTooltip.hint:find("Priced 1 of 2") and GameTooltip.hint:find("Above 1,000"))
        planInput:SetText("AC1;2;B1:5+B2:1;END")
        load:click()
        prices[1][2]=1
        local read=C_MerchantFrame.GetItemInfo
        C_MerchantFrame.GetItemInfo=function(i) prices[i][2]=prices[i][2]+1;return read(i) end
        point:click()
        assert(GameTooltip.hint:find("Open merchant"))
        C_MerchantFrame.GetItemInfo=read
        stacks[0][1].isLocked=true
        point:click()
        assert(GameTooltip.hint:find("Open merchant"))
        stacks[0][1].isLocked=false
        MerchantFrame.selectedTab=2
        point:click()
        assert(GameTooltip.hint:find("Open merchant"))
        point.scripts.OnLeave(point)
        MerchantFrame,C_MerchantFrame=savedFrame,savedMerchant
        GetMerchantNumItems,GetMerchantItemID=savedNum,savedID
        C_Container.GetContainerNumFreeSlots=savedFree
    end
    follow:click()
    assert(progress.text:find("2 x Silk",1,true) and #sent==4)
    assert(lastPill.shown and lastPill.h>=38, "2-line tooltip pill must show before measuring height")
    hide:click()
    stacks[0][1].stackCount=5
    stacks[0][2]={itemID=2,stackCount=1}
    fire("BAG_UPDATE_DELAYED")
    assert(progress.text=="Bags: 2/2 covered" and follow.text=="Pause")
    stacks[0][1].isLocked=true
    fire("BAG_UPDATE_DELAYED")
    assert(progress.text=="Bags: Counts unavailable")
    stacks[0][1].isLocked=false
    stacks[0][1].stackCount=1
    fire("BAG_UPDATE_DELAYED")
    assert(progress.text:find("4 x Silk",1,true) and #sent==4)
    start:click()
    follow:click()
    assert(progress.text=="" and follow.text=="Watch")
    clear:click()
    assert(not events.BAG_UPDATE_DELAYED and progress.text=="")
    do
        local oldTalents=AO.collectors.talents
        local base="AT1;SHAMAN;"..string.rep("0",50)..";"
        local code=base.."010102;END"
        for _,path in ipairs({"","0","00","99","03","010101010101","01|a"}) do
            assert(not AO.ParseTalentPath(base..path..";END"))
        end
        local path=assert(AO.ParseTalentPath(code))
        local defs={}
        for i,node in ipairs(path.nodes) do defs[tostring(node.id)]={node_id=i,purchased_rank=0,max_rank=node.cap} end
        local staged=false
        AO.collectors.talents=function()
            return {definition_allocation={definitions=defs},observed_node_count=50,staged_changes_observed=staged}
        end
        planInput:SetText(code)
        load:click()
        assert(title.text=="Convection  1/5" and follow.text=="Watch" and point.text=="Check",title.text)
        follow:click()
        assert(progress.text:find("Convection 1"))
        defs["900000"]={node_id=1,max_rank=1,purchased_rank=1}
        fire("TRAIT_CONFIG_UPDATED")
        assert(progress.text=="Talents: check path" and feedback.text:find("unavailable"))
        defs["900000"]=nil
        hide:click()
        defs["134234"].purchased_rank=1
        fire("TRAIT_CONFIG_UPDATED")
        assert(progress.text:find("Convection 2"))
        staged=true
        fire("PLAYER_TALENT_UPDATE")
        assert(progress.text=="Talents: check path" and feedback.text:find("pending"))
        staged=false
        defs["134233"].purchased_rank=1
        fire("PLAYER_TALENT_UPDATE")
        assert(feedback.text:find("Ranks differ"))
        defs["134234"].purchased_rank=2
        fire("TRAIT_CONFIG_UPDATED")
        assert(progress.text=="Talent path complete")
        combat=true
        fire("PLAYER_REGEN_DISABLED")
        assert(feedback.text:find("combat"))
        combat=false
        fire("PLAYER_REGEN_ENABLED")
        start:click()
        point:click()
        assert(title.text=="Talent path complete" and #sent==4)
        clear:click()
        assert(not next(events) and progress.text=="" and point.text=="Point")
        AO.collectors.talents=oldTalents
    end
    do
        local guide=assert(buttons[12])
        local oldEnum,oldTrack,oldInfo,oldNum,oldCrit,oldSecret=
            Enum,C_ContentTracking,GetAchievementInfo,GetAchievementNumCriteria,GetAchievementCriteriaInfo,issecretvalue
        local secretText,secretDone,secretQty,secretReq="SecretCriterion",true,42,99
        issecretvalue=function(v) return v==secretText or v==secretDone or v==secretQty or v==secretReq end
        Enum={ContentTrackingType={Achievement=7}}
        C_ContentTracking={GetTrackedIDs=function() return {201} end}
        GetAchievementInfo=function(id)
            return id,"Secret Guard",10,false,nil,nil,nil,"Verify secret criteria.",0,0,"",false,false
        end
        GetAchievementNumCriteria=function() return 5 end
        GetAchievementCriteriaInfo=function(_,i)
            if i==1 then return "Visible",0,false,1,4 end
            if i==2 then return secretText,0,false,1,3 end
            if i==3 then return "SecretDone",0,secretDone,1,3 end
            if i==4 then return "SecretQty",0,false,secretQty,3 end
            return "SecretReq",0,false,1,secretReq
        end
        guide:click()
        assert(GameTooltip.shown and GameTooltip.hint:find("Visible - 1/4 (3 left)",1,true),GameTooltip.hint)
        assert(GameTooltip.hint:find("Criterion 2 (name unavailable) - 1/3 (2 left)",1,true),GameTooltip.hint)
        assert(GameTooltip.hint:find("SecretDone - status unknown",1,true),GameTooltip.hint)
        assert(GameTooltip.hint:find("SecretQty - incomplete, amount unknown",1,true),GameTooltip.hint)
        assert(GameTooltip.hint:find("SecretReq - incomplete, amount unknown",1,true),GameTooltip.hint)
        assert(not GameTooltip.hint:find("SecretCriterion",1,true))
        guide.scripts.OnLeave()
        Enum,C_ContentTracking,GetAchievementInfo,GetAchievementNumCriteria,GetAchievementCriteriaInfo,issecretvalue=
            oldEnum,oldTrack,oldInfo,oldNum,oldCrit,oldSecret
    end
    hide:click()
    C_Container,C_Item.GetItemInfo,GetInventoryItemID=savedBags,savedInfo,savedWorn
end
