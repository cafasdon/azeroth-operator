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
end
