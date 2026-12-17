-- Exercise the real packaged adapter, collectors, event callback and export.
local AO, events, timers = {}, {}, {}
local combat, locked, missing, badCount, changed, wallet = false, false, false, false, false, 0
local name, quantity, equipped, reads = "Synthetic", 2, 700, 0
SlashCmdList = {}
local notice
function print(text) notice = text end
function GetBuildInfo() return "1.60.1", "70938", "", 16001 end
function UnitName() return name end
function GetRealmName() return "Offline" end
function InCombatLockdown() return combat end
function GetServerTime() return 1735689600 end
function date() return "2025-01-01T00:00:00Z" end
function UnitLevel() return 22 end
function UnitClass() return "Shaman", "SHAMAN" end
function UnitRace() return "Dwarf", "Dwarf" end
function GetMoney() wallet=wallet+1; return 50 end
function GetInventoryItemID(_, slot) if slot==16 then return equipped end end
function GetInventoryItemLink(_, slot) if slot==16 then return "item:"..equipped end end
C_Item = {GetItemInfoInstant=function(link) return tonumber(link:match("^item:(%d+)$")) end}
ItemLocation={CreateFromBagAndSlot=function(_,b,s) return b.."/"..s end,
    CreateFromEquipmentSlot=function(_,slot) return "worn"..slot end}
C_Item.GetItemGUID=function(loc) if loc=="worn16" then return "instance" end end
NUM_TOTAL_EQUIPPED_BAG_SLOTS=4
C_Container = {
    GetContainerNumSlots=function(bag) return bag==0 and 2 or 0 end,
    GetContainerNumFreeSlots=function() return badCount and 2 or 1,0 end,
    GetContainerItemInfo=function(bag,slot)
        reads=reads+1
        if bag==0 and slot==1 then
            local link
            if not missing then link="item:600" end
            return {itemID=600,stackCount=quantity,hyperlink=link,isLocked=locked}
        end
    end,
}
C_Timer={After=function(delay, callback)
    assert(delay==5 or delay==0.5); timers[#timers+1]=callback
end}
local function fire(event) assert(events[event]); events[event](nil,event) end
local function tick() assert(#timers==1); table.remove(timers,1)() end
for _,file in ipairs({"Adapter.lua","Collectors.lua"}) do
    assert(loadfile(file))("AzerothOperator", AO)
end
local buttons, labels, plates, insets, sounds = {}, {}, {}, {}, {}
UISpecialFrames = {}
BackdropTemplateMixin = {}
SOUNDKIT = {
    IG_CHARACTER_INFO_OPEN = 839,
    IG_CHARACTER_INFO_CLOSE = 840,
    IG_ABILITY_OPEN = 836,
    IG_ABILITY_CLOSE = 837,
    IG_MAINMENU_OPTION_CHECKBOX_ON = 856,
}
function PlaySound(id) sounds[#sounds+1] = id end
local rejectedEvent
local function noop() end
local function widget()
    local frame={scripts={},enabled=true,shown=true,level=1}
    for _,method in ipairs({"SetSize","SetPoint","SetFrameStrata","SetAllPoints","SetColorTexture","SetMovable",
        "SetClampedToScreen","EnableMouse","RegisterForDrag","SetWidth","SetOwner","ClearAllPoints",
        "SetAlpha","SetTexCoord","SetJustifyH","SetBlendMode","AddMaskTexture","SetBackdropColor",
        "SetBackdropBorderColor"}) do
        frame[method]=noop
    end
    function frame:SetScript(kind, fn) self.scripts[kind]=fn end
    function frame:GetScript(kind) return self.scripts[kind] end
    function frame:HookScript(kind, fn)
        local prev = self.scripts[kind]
        self.scripts[kind] = function(...)
            if prev then prev(...) end
            fn(...)
        end
    end
    function frame:RegisterEvent(event)
        if event==rejectedEvent then return false end
        events[event]=self.scripts.OnEvent
    end
    function frame:UnregisterAllEvents() events={} end
    function frame:SetSize(w,h) self.w,self.h=w,h end
    function frame:GetWidth() return self.w or 0 end
    function frame:SetHeight(h) self.h=h end
    function frame:SetFrameStrata(s) self.strata=s end
    function frame:SetClampedToScreen(v) self.clamped=v end
    function frame:SetToplevel(v) self.toplevel=v end
    function frame:GetFrameLevel() return self.level end
    function frame:SetFrameLevel(n) self.level=n end
    function frame:SetHighlightTexture(tex, mode) self.highlight, self.highlightMode = tex, mode end
    function frame:SetBackdrop(cfg) self.backdrop = cfg end
    function frame:SetVertexColor(r,g,b,a) self.red,self.green,self.blue,self.alpha=r,g,b,a end
    function frame:GetStringWidth()
        if self.ownerFrame and not self.ownerFrame.shown then return 0 end
        return #(self.text or "") * 6
    end
    function frame:GetStringHeight()
        if self.ownerFrame and not self.ownerFrame.shown then return 0 end
        return (self.text and self.text:find("\n",1,true)) and 28 or 14
    end
    function frame:CreateMaskTexture()
        local m = widget()
        self.masks = self.masks or {}
        self.masks[#self.masks+1] = m
        return m
    end
    function frame:SetPoint(pt,rel,relPt,x,y)
        self.point,self.rel,self.relPt=pt,rel,relPt
        if type(rel)=="number" then self.x,self.y=rel,relPt else self.x,self.y=x,y end
    end
    function frame:GetFontString()
        self.caption=self.caption or widget()
        return self.caption
    end
    function frame:SetTexture(path) self.texture=path end
    function frame:CreateTexture(_,layer,_,sub)
        local texture=widget()
        self[layer]=texture
        if layer=="OVERLAY" and sub==1 then self.OVERLAY_BORDER=texture end
        if layer=="OVERLAY" and sub==2 then self.OVERLAY_GLOW=texture end
        if layer=="OVERLAY" and sub==3 then self.OVERLAY_PIP=texture end
        if layer=="BORDER" then plates[#plates+1]=texture end
        return texture
    end
    function frame:CreateFontString() local f=widget(); f.ownerFrame=self; labels[#labels+1]=f; return f end
    function frame:SetText(value)
        self.text=value
        if self.scripts.OnTextChanged then self.scripts.OnTextChanged(self) end
    end
    function frame:GetText() return self.text or "" end
    function frame:HasFocus() return self.focused == true end
    function frame:SetFocus()
        self.focused = true
        if self.scripts.OnEditFocusGained then self.scripts.OnEditFocusGained(self) end
    end
    function frame:ClearFocus()
        self.focused = false
        if self.scripts.OnEditFocusLost then self.scripts.OnEditFocusLost(self) end
    end
    frame.SetAutoFocus,frame.SetMaxLetters=noop,noop
    function frame:SetEnabled(value) self.enabled=value end
    function frame:AddLine(value) self.hint=value end
    function frame:StartMoving() self.moving=true end
    function frame:StopMovingOrSizing() self.moving=false end
    function frame:Show()
        local was=self.shown
        self.shown=true
        if not was and self.scripts.OnShow then self.scripts.OnShow(self) end
    end
    function frame:Hide()
        local was=self.shown
        self.shown=false
        if was and self.scripts.OnHide then self.scripts.OnHide(self) end
    end
    function frame:IsShown() return self.shown end
    function frame:IsVisible() return self.shown and (not self.parent or self.parent:IsVisible()) end
    function frame:click() assert(self.enabled); self.scripts.OnClick(self) end
    return frame
end
UIParent,GameTooltip=widget(),widget()
UIParent:SetSize(1920,1080)
local panel,planInput,lastBook,lastPill
function CreateFrame(kind,name,parent,template)
    local f=widget()
    f.name,f.parent,f.template=name,parent,template
    if template=="PortraitFrameTemplate" then
        f.Bg=widget()
        f.PortraitContainer={portrait=widget(),CreateMaskTexture=f.CreateMaskTexture}
        f.CloseButton=widget()
        f.CloseButton.level=510
        function f:SetTitle(t) self.nativeTitle=t end
        function f:SetPortraitToAsset(p) self.portraitAsset=p end
    elseif template=="InsetFrameTemplate" then
        f.Bg=widget()
        f.NineSlice=widget()
        insets[#insets+1]=f
    elseif template=="BackdropTemplate" then
        lastPill=f
    end
    if name=="AzerothOperatorRouteBook" then lastBook=f end
    if kind=="Button" then buttons[#buttons+1]=f
    elseif kind=="EditBox" then planInput=f
    elseif name=="AzerothOperatorPanel" or (parent==UIParent and not name and not panel) then panel=f end
    return f
end
local realNextTurnIn=AO.NextTurnIn
AO.NextTurnIn=nil
combat=arg[3]=="combat-reload"
if not combat then
    local origCF,origSlash=CreateFrame,SlashCmdList
    local orphan=0
    SlashCmdList={}
    function CreateFrame(kind,_,parent)
        local f=widget()
        if kind=="Button" and parent==UIParent then orphan=orphan+1 end
        return f
    end
    local brokenAO={family="forever",variant="live",interface=16001,
        GearPanel=function() error("simulated partial panel error") end}
    assert(loadfile("Core.lua"))("AzerothOperator",brokenAO)
    assert(orphan==0)
    CreateFrame,SlashCmdList=origCF,origSlash
    buttons,labels,plates,insets,events,sounds={},{},{},{},{},{}
    UISpecialFrames={}
end
assert(loadfile("Core.lua"))("AzerothOperator", AO)
if combat then
    assert(#buttons==0)
    AzerothOperatorAutoStart="Bags"
    fire("PLAYER_ENTERING_WORLD")
    assert(#buttons==0 and not next(timers))
    combat=false
    fire("PLAYER_REGEN_ENABLED")
    tick()
    assert(buttons[19].text=="Auto: Bags" and buttons[20].text=="Azeroth" and events.BAG_UPDATE_DELAYED and wallet==0)
    assert(AzerothOperatorExport and buttons[1].text=="Stop inventory refresh")
    return
end
assert(buttons[19].text=="Remember" and buttons[20].text=="Azeroth")
-- Re-index launcher to slot 7 so downstream read-only fragments keep fixed indices.
table.insert(buttons,7,table.remove(buttons))
fire("PLAYER_ENTERING_WORLD")
local refresh,manual,includeWallet,route,paste,close,launcher=unpack(buttons)
local remember=assert(buttons[20])
assert(remember.text=="Remember" and not AzerothOperatorAutoStart)
assert(#timers==0 and not next(events))
assert(launcher and launcher.text=="Azeroth" and not panel.shown and not paste.enabled and not route.enabled)
-- Native Blizzard PortraitFrameTemplate, InsetFrameTemplate and circular minimap medallion checks.
assert(panel.template=="PortraitFrameTemplate" and panel.name=="AzerothOperatorPanel" and panel.strata=="DIALOG")
assert(panel.nativeTitle=="Azeroth Operator" and panel.portraitAsset=="Interface\\Icons\\INV_Misc_Orb_01")
assert(panel.toplevel==true and #UISpecialFrames==1 and UISpecialFrames[1]=="AzerothOperatorPanel")
assert(#insets==3 and panel.aoContent and panel.aoContent.level>insets[1].level)
assert(panel.aoDragBar and panel.aoDragBar.level>panel.aoContent.level and panel.CloseButton.level>panel.aoDragBar.level)
-- Ensure Gear Review description and feedback have >= 58px vertical separation and fit inside Inset 3.
assert(labels[5].y - labels[3].y >= 58, "description/feedback overlap risk")
assert(launcher.w==32 and launcher.h==32 and launcher.caption and not launcher.caption.shown)
assert(launcher.BACKGROUND.texture=="Interface\\Minimap\\UI-Minimap-Background")
assert(launcher.ARTWORK.texture=="Interface\\Icons\\INV_Misc_Orb_01" and launcher.ARTWORK.w==20)
assert(launcher.OVERLAY_BORDER.texture=="Interface\\Minimap\\MiniMap-TrackingBorder" and launcher.OVERLAY_BORDER.w==54)
assert(launcher.OVERLAY_GLOW.texture=="Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")
assert(launcher.highlight=="Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight" and launcher.highlightMode=="ADD")
assert(not launcher.OVERLAY_GLOW.shown and not launcher.OVERLAY_PIP.shown)
-- Right-click does not nudge; left-click nudges and drag-stop restores icon cleanly.
launcher.scripts.OnMouseDown(launcher, "RightButton"); assert(launcher.ARTWORK.x==6 and launcher.ARTWORK.y==-5)
launcher.scripts.OnMouseDown(launcher, "LeftButton"); assert(launcher.ARTWORK.x==7 and launcher.ARTWORK.y==-6)
launcher.scripts.OnDragStart(launcher); assert(launcher.moving)
launcher.scripts.OnDragStop(launcher); assert(not launcher.moving and launcher.ARTWORK.x==6 and launcher.ARTWORK.y==-5)
-- Drag bar moves panel and OnHide stops movement cleanly.
panel:Show()
panel.aoDragBar.scripts.OnDragStart(panel.aoDragBar); assert(panel.moving)
panel.CloseButton:click(); assert(not panel.shown and not panel.moving)
-- Placeholder stays hidden while EditBox has keyboard focus even when cleared to empty.
local planHint = labels[#labels]
assert(planHint.text:find("gear plan", 1, true) and planHint.shown)
planInput:SetFocus(); assert(not planHint.shown)
planInput:SetText("abc"); assert(not planHint.shown)
planInput:SetText(""); assert(not planHint.shown)
planInput:ClearFocus(); assert(planHint.shown)
for _,b in ipairs(buttons) do
    if b~=close and b~=launcher then
        assert(b.h==22, b.text)
        assert(b.caption and b.caption.x==-6, b.text)
        assert(b.ARTWORK and b.ARTWORK.texture:find("Interface\\Icons\\",1,true)==1, b.text)
        assert(b.ARTWORK.w==14 and b.ARTWORK.h==14, b.text)
        assert(b.BORDER and b.BORDER.w==16 and b.BORDER.h==16 and b.BORDER.h<b.h, b.text)
    end
end
-- Fallback window creation (and no-HookScript fallback) still succeeds cleanly when PortraitFrameTemplate is unavailable.
do
    local origCF=CreateFrame
    function CreateFrame(kind,name,parent,template)
        if template=="PortraitFrameTemplate" then error("template missing") end
        local f=origCF(kind,name,parent,template)
        f.HookScript=nil
        return f
    end
    local fb=AO.NativeUI.window("AzerothFallbackTest",nil,300,200,"Fallback","Interface\\Icons\\INV_Misc_Orb_01")
    CreateFrame=origCF
    assert(fb and fb.BACKGROUND and fb.BACKGROUND.texture=="Interface\\DialogFrame\\UI-DialogBox-Background")
    assert(not fb.aoHasNativeTitle and fb.w==300 and fb.h==200)
end
launcher.scripts.OnEnter(launcher); assert(GameTooltip.shown and GameTooltip.hint:find("Drag"))
launcher.scripts.OnLeave(); assert(not GameTooltip.shown)
local soundCount=#sounds
launcher:click(); assert(panel.shown and launcher.OVERLAY_GLOW.shown and labels[2].text:find("|cffaaaaaaOff|r",1,true))
assert(sounds[soundCount+1]==SOUNDKIT.IG_CHARACTER_INFO_OPEN)
close:click(); assert(not panel.shown and not launcher.OVERLAY_GLOW.shown)
assert(sounds[#sounds]==SOUNDKIT.IG_CHARACTER_INFO_CLOSE)
local calls,imports=0,0
AO.NextTurnIn=function() calls=calls+1; return "Ready | guard" end
SLASH_TOMTOM_PASTE1="/ttpaste"
SlashCmdList.TOMTOM_PASTE=function(value) assert(value==""); imports=imports+1; TomTomPaste=widget() end
launcher:click(); assert(panel.shown and paste.enabled and route.enabled)
combat=true; route:click(); paste:click(); manual:click(); refresh:click()
assert(calls==0 and imports==0 and reads==0)
combat=false; route:click(); assert(calls==1 and labels[3].text=="Ready   guard")
paste:click(); assert(imports==1 and not panel.shown)
launcher:click(); paste:click(); assert(imports==1 and not panel.shown)
launcher:click()
local toggle=SlashCmdList.AZEROTHOPERATORINVENTORY
toggle("status"); assert(not next(events) and not AzerothOperatorExport and reads==0)
combat=true; toggle("on"); assert(not next(events) and reads==0)
combat=false; refresh:click(); assert(AzerothOperatorExport,notice)
assert(refresh.text=="Stop inventory refresh" and labels[2].text:find("|cff80ff60On|r",1,true))
assert(launcher.OVERLAY_PIP.shown and launcher.OVERLAY_PIP.green==0.92)
refresh.scripts.OnEnter(refresh)
assert(GameTooltip.text=="Stop inventory refresh")
refresh.scripts.OnLeave()
do
    local help=assert(buttons[19])
    assert(help.text=="Quest help" and help.x==74 and route.x==-74)
    local oldApi,oldTom,oldSecret=C_QuestLog,TomTom,issecretvalue
    local id,failed,ready,x=126,false,false,0.25
    local pins,arrows=0,0
    C_QuestLog={
        GetSelectedQuest=function() return id end,
        IsOnQuest=function(q) return q==126 or q==127 end,
        IsFailed=function() return failed end,
        ReadyForTurnIn=function() return ready end,
        GetTitleForQuestID=function() return "Missing pages" end,
        GetNumQuestObjectives=function() return 2 end,
        GetQuestObjectives=function() return {
            {finished=true,text="Already done"},
            {finished=false,text="Pages",type="item",numFulfilled=2,numRequired=5}
        } end,
        GetRequiredMoney=function() return 10408 end,
        GetTimeAllowed=function() return 120,50 end,
        GetNextWaypoint=function() return 1411,x,0.75 end,
        GetNextWaypointText=function() return "Cross the bridge" end
    }
    local arrowDist,arrowTitle
    TomTom={AddWaypoint=function(_,map,a,b,opts)
        assert(map==1411 and a==.25 and b==.75 and not opts.persistent and not opts.crazy)
        pins=pins+1
        return {title="Stale title",arrivaldistance=10}
    end,SetCrazyArrow=function(_,_,dist,title) arrowDist,arrowTitle=dist,title; arrows=arrows+1 end}
    local function hover()
        help.scripts.OnEnter(help)
        assert(GameTooltip.shown)
        return GameTooltip.hint
    end
    local body=hover()
    assert(body:find("Pages (3 left)",1,true) and not body:find("Already done"))
    assert(body:find("70 s") and body:find("1g 4s 8c") and body:find("Cross the bridge"))
    assert(pins==0 and GameTooltip.text:find("Missing pages"))
    help:click()
    assert(pins==1 and arrows==1 and arrowDist==10 and arrowTitle=="AO - Quest #126 - Missing pages")
    x=.26; help:click()
    assert(labels[3].text:find("Quest changed"))
    x=.25; id=127; help:click()
    id=126; ready=true; help:click()
    assert(hover():find("Ready to turn in"))
    failed=true; help:click()
    assert(hover():find("restart"))
    failed=nil; help:click()
    assert(hover():find("unavailable"))
    failed=false; ready=false; x=0
    assert(hover():find("No game waypoint")); help:click()
    x=.25
    issecretvalue=function(v) return v==.25 or v=="Pages" end
    body=hover()
    assert(not body:find("Pages") and body:find("No game waypoint"))
    help:click()
    issecretvalue=oldSecret
    id=0; assert(hover():find("Select an active")); help:click()
    id=126; hover(); combat=true; help:click()
    assert(hover():find("outside combat"))
    combat=false; hover(); help.scripts.OnLeave(help); help:click()
    assert(not GameTooltip.shown and pins==1 and arrows==1)
    TomTom.AddWaypoint=function() return true end
    hover(); help:click()
    assert(arrows==2 and arrowDist==nil and arrowTitle=="AO - Quest #126 - Missing pages")
    help.scripts.OnLeave(help)
    C_QuestLog,TomTom=oldApi,oldTom
end
do
    local guide=assert(buttons[16])
    assert(guide.text=="Recipe help" and guide.x==74 and buttons[15].x==-74)
    local oldFrame,oldProf,oldTrade,oldEnum=ProfessionsFrame,Professions,C_TradeSkillUI,Enum
    local oldInfo=C_Item.GetItemInfo
    local info={recipeID=123,name="Sturdy coat",learned=true}
    local function slot(id,n)
        return {required=true,reagents={{itemID=id}},variableQuantities={},quantityRequired=n}
    end
    local slots={slot(600,1),slot(600,1),slot(601,2)}
    local form={IsVisible=function() return true end,GetRecipeInfo=function() return info end,
        recipeSchematic={recipeID=123,isRecraft=false,recipeType=1,reagentSlotSchematics=slots}}
    ProfessionsFrame={CraftingPage={SchematicForm=form}}
    Professions={InLocalCraftingMode=function() return true end}
    Enum={TradeskillRecipeType={Item=1,Enchant=2}}
    C_TradeSkillUI={IsNPCCrafting=function() return false end,
        GetRecipeCooldown=function() return 60,false,0,2 end,
        GetRecipeRequirements=function() return {{name="Needle",met=false,type=1}} end}
    C_Item.GetItemInfo=function(id) return id==600 and "Cloth" or "Thread" end
    local function hover()
        guide.scripts.OnEnter(guide)
        return GameTooltip.hint
    end
    local body=hover()
    assert(body:find("Missing: Needle") and body:find("Charges: 0/2") and body:find("Cooldown: 60 s"))
    assert(body:find("Thread 0/2") and body:find("Cloth 2/2") and body:find("cover 0 crafts"))
    guide:click()
    assert(GameTooltip.text=="Sturdy coat x 5" and GameTooltip.hint:find("Cloth 2/10"))
    guide:click(); guide:click(); assert(GameTooltip.text=="Sturdy coat x 20")
    guide:click(); assert(GameTooltip.text=="Sturdy coat x 1")
    locked=true; assert(hover():find("wait for bag changes")); locked=false
    badCount=true; assert(hover():find("wait for bag changes")); badCount=false
    info.learned=false; assert(hover():find("not learned")); info.learned=true
    slots[1].variableQuantities={1}; assert(hover():find("Choose reagents"))
    combat=true; assert(hover():find("outside combat")); combat=false
    guide.scripts.OnLeave(guide)
    ProfessionsFrame,Professions,C_TradeSkillUI,Enum=oldFrame,oldProf,oldTrade,oldEnum
    C_Item.GetItemInfo=oldInfo
end
local initial=AzerothOperatorExport
do
    assert(not events.MERCHANT_SHOW)
    toggle("off")
    AzerothOperatorRewardsReady=true
    UnitPowerType=function() return 0 end
    UnitPowerMax=function(unit,kind,raw)
        assert(unit=="player" and kind==0 and raw==nil)
        return 1472
    end
    AO.Capture(false)
    local mana=assert(AzerothOperatorRewardsData)
    local exp0=assert(io.open("mana-export.lua","wb"))
    exp0:write('AzerothOperatorExport = "'..AzerothOperatorExport..'"\n')
    exp0:close()
    local file=assert(io.open("mana.lua","wb"))
    file:write('AzerothOperatorRewardsData = "'..mana..'"')
    file:close()
    do
        local savedEquipped,savedPower=equipped,UnitPowerMax
        equipped=702
        UnitPowerMax=function(unit,kind,raw)
            assert(unit=="player" and kind==0 and raw==nil)
            return 1100
        end
        AO.Capture(false)
        local altExport=assert(io.open("mana-alt-export.lua","wb"))
        altExport:write('AzerothOperatorExport = "'..AzerothOperatorExport..'"\n')
        altExport:close()
        local altMana=assert(io.open("mana-alt.lua","wb"))
        altMana:write('AzerothOperatorRewardsData = "'..assert(AzerothOperatorRewardsData)..'"')
        altMana:close()
        equipped,UnitPowerMax=savedEquipped,savedPower
    end
    do
        local original,api=AO.collectors.tracked_achievements,GetAchievementCriteriaInfo
        AO.collectors.tracked_achievements=function()
            return {coverage="tracked_player_achievements_only",entries={["101"]={
                name="Hunter",points=10,completed=false,earned_by_character=false,account_wide=false,criteria={
                ["1"]={completed=false,criterion_id=77},["2"]={completed=false,criterion_id=78},
                ["3"]={completed=true,criterion_id=77},["4"]={completed=false,criterion_id=77}}}}}
        end
        GetAchievementCriteriaInfo=function(id,index)
            assert(id==101)
            return index==4 and "|unsafe" or "Wolf",0,false,0,1,"Private contributor",0,99,nil,77
        end
        AO.Capture(false)
        local exp=assert(io.open("achievement-export.lua","wb"))
        exp:write('AzerothOperatorExport = "'..AzerothOperatorExport..'"\n')
        exp:close()
        local out=assert(io.open("achievement.lua","wb"))
        out:write('AzerothOperatorRewardsData = "'..AzerothOperatorRewardsData..'"')
        out:close()
        AO.collectors.tracked_achievements,GetAchievementCriteriaInfo=original,api
    end
    local function rejected()
        AO.Capture(false)
        assert(not AzerothOperatorRewardsData)
    end
    issecretvalue=function(value) return value==1472 end
    rejected()
    issecretvalue=nil
    local calls=0
    UnitPowerType=function() calls=calls+1;return calls-1 end
    rejected()
    UnitPowerType=function() return 0 end
    UnitPowerMax=function() calls=calls+1;return calls end
    rejected()
    for _,value in ipairs({0,100001,1.5,"999"}) do
        UnitPowerMax=function() return value end
        rejected()
    end
    UnitPowerType,UnitPowerMax=nil,nil
    do
        local oldApi,oldLegacy=C_QuestLog,GetQuestsCompleted
        local done={155}
        C_QuestLog={GetAllCompletedQuestIDs=function() return done end}
        toggle("on")
        local before=assert(AzerothOperatorRewardsData)
        done={155,167,4294967295}
        fire("QUEST_TURNED_IN");tick()
        assert(AzerothOperatorRewardsData and AzerothOperatorRewardsData~=before)
        local out=assert(io.open("history.lua","wb"))
        out:write('AzerothOperatorRewardsData = "'..AzerothOperatorRewardsData..'"')
        out:close()
        toggle("off")
        for _,bad in ipairs({{1,1},{0},{1.5},{false},{"155"},{4294967296},{}}) do
            done=bad
            rejected()
        end
        done={155}
        issecretvalue=function(v) return v==155 end
        rejected()
        issecretvalue=nil
        C_QuestLog={}
        GetQuestsCompleted=function(target) target[155]=true end
        AO.Capture(false)
        assert(AzerothOperatorRewardsData==before)
        C_QuestLog,GetQuestsCompleted=oldApi,oldLegacy
    end
    toggle("on")
    local shopExport=AzerothOperatorExport
    MerchantFrame={IsVisible=function() return true end,selectedTab=1}
    local id=20
    function GetMerchantNumItems() return 1 end
    function GetMerchantItemID() return id end
    C_MerchantFrame={GetItemInfo=function()
        return {price=75,stackCount=3,numAvailable=-1,hasExtendedCost=false}
    end}
    local oldMap=C_Map
    C_Map={GetBestMapForUnit=function() return 84 end,
        GetPlayerMapPosition=function() return {GetXY=function() return 0.123456,0.78 end} end}
    for i=1,5 do
        id=20+i
        fire("MERCHANT_SHOW");fire("MERCHANT_UPDATE");tick()
    end
    assert(AzerothOperatorExport==shopExport and wallet==0)
    assert(labels[2].text:find("Shops: 4",1,true),labels[2].text)
    local observed=assert(AzerothOperatorRewardsData)
    local output=assert(io.open("shops.lua","wb"))
    output:write('AzerothOperatorRewardsData = "'..observed..'"')
    output:close()
    local oldStock=AO.collectors.merchant_stock
    local huge={}
    for slot=1,4500 do
        huge[tostring(slot)]={item_id=10000+slot,available=-1,extended_cost=false,bundle_size=1,price_copper=75}
    end
    AO.collectors.merchant_stock=function() return huge end
    fire("MERCHANT_SHOW");tick()
    AO.collectors.merchant_stock=oldStock
    assert(AzerothOperatorRewardsData==observed)
    id=25
    fire("MERCHANT_SHOW");tick()
    assert(AzerothOperatorRewardsData==observed and labels[2].text:find("Shops: 4",1,true))
    C_Map=oldMap
    id=88
    fire("MERCHANT_UPDATE");combat=true;tick();combat=false
    assert(AzerothOperatorRewardsData==observed)
    fire("MERCHANT_SHOW");toggle("off");tick()
    assert(AzerothOperatorRewardsData==observed)
    MerchantFrame=nil
    AzerothOperatorRewardsReady=nil
    AzerothOperatorRewardsData=nil
    toggle("on")
    assert(AzerothOperatorExport==initial)
end
-- Test the event without bag or equipment updates. Exercise the packaged
-- bank readers, including a slot that is still locked during a transfer.
local bankShown,bankFrameShown,bankLocked,accountVisible,accountEmpty,charEmpty=false,false,false,false,false,false
BankFrame={IsShown=function() return bankFrameShown end}
Enum={BankType={Character=0,Account=2}}
C_Bank={
    CanViewBank=function(k) return bankShown and (k==0 or accountVisible) end,
    FetchNumPurchasedBankTabs=function(k)
        if k==0 and charEmpty then return 0 end
        return k==2 and accountEmpty and 0 or 1
    end,
    FetchPurchasedBankTabData=function(k)
        if (k==0 and charEmpty) or (k==2 and accountEmpty) then return {} end
        return {{ID=k==0 and 7 or 8,bankType=k}}
    end,
}
local normalSlots,normalFree,normalInfo=C_Container.GetContainerNumSlots,C_Container.GetContainerNumFreeSlots,C_Container.GetContainerItemInfo
C_Container.GetContainerNumSlots=function(bag)
    if bag==7 or bag==8 then return 2 end
    return normalSlots(bag)
end
C_Container.GetContainerNumFreeSlots=function(bag)
    if bag==7 or bag==8 then return 1 end
    return normalFree(bag)
end
C_Container.GetContainerItemInfo=function(bag,slot)
    if bag==7 or bag==8 then
        if slot==2 then return {itemID=800+bag,stackCount=3,hyperlink="item:"..(800+bag),isLocked=bankLocked} end
        return
    end
    return normalInfo(bag,slot)
end
bankShown=true
for i=1,5 do fire("BANKFRAME_OPENED") end
assert(labels[2].text:find("|cffffd100Pending|r",1,true) and #timers==1)
tick()
assert(AzerothOperatorExport~=initial and labels[2].text:find("Banks: Character"))
local bankExport=AzerothOperatorExport
fire("BANKFRAME_OPENED"); bankShown=false; tick()
assert(AzerothOperatorExport==bankExport and labels[2].text:find("|cffff6060Incomplete|r",1,true))
bankShown,bankLocked,accountVisible,accountEmpty=true,true,true,true
fire("BANKFRAME_OPENED"); tick()
assert(AzerothOperatorExport==bankExport)
bankLocked,accountEmpty=false,false
combat=true; fire("BANKFRAME_OPENED")
assert(#timers==0 and AzerothOperatorExport==bankExport)
combat=false; fire("PLAYER_REGEN_ENABLED"); tick()
assert(labels[2].text:find("Banks: Both") and wallet==0)
local bankFile=assert(io.open("bank-export.lua","wb"))
bankFile:write('AzerothOperatorExport = "'..AzerothOperatorExport..'"\n')
bankFile:close()
local bothBanks=AzerothOperatorExport
bankShown=false
fire("BANKFRAME_OPENED"); fire("BAG_UPDATE_DELAYED"); tick()
assert(AzerothOperatorExport==bothBanks and labels[2].text:find("Banks: Both"))
fire("BAG_UPDATE_DELAYED"); fire("BANKFRAME_OPENED"); tick()
assert(AzerothOperatorExport==bothBanks)
fire("BAG_UPDATE_DELAYED"); tick()
assert(AzerothOperatorExport==bothBanks)
-- 0-tab character bank succeeds cleanly when CanViewBank is true (even with BankFrame hidden).
bankShown,charEmpty=true,true
local emptyChar=AO.collectors.character_bank()
assert(type(emptyChar)=="table" and not next(emptyChar))
charEmpty=false
-- Partial bank capture must never overwrite Both when bankOnly or carried items are unchanged.
bankShown,accountVisible=true,false
fire("BANKFRAME_OPENED"); tick()
assert(AzerothOperatorExport==bothBanks and labels[2].text:find("Banks: Both")
    and labels[2].text:find("|cffff6060Incomplete|r",1,true))
fire("BAG_UPDATE_DELAYED"); tick()
assert(AzerothOperatorExport==bothBanks and labels[2].text:find("Banks: Both"))
bankShown,accountVisible=false,true
-- A turn-in changes the quest log even when carried items stay the same.
do
    local oldApi=C_QuestLog
    toggle("off")
    AzerothOperatorRewardsReady=true
    local done={}
    C_QuestLog={GetAllCompletedQuestIDs=function() return done end}
    bankShown=true;toggle("on");bankShown=false
    assert(labels[2].text:find("Banks: Both"))
    done={155}
    fire("QUEST_TURNED_IN");tick()
    assert(AzerothOperatorRewardsData and labels[2].text:find("Banks: None"))
    toggle("off")
    C_QuestLog=oldApi
    AzerothOperatorRewardsReady,AzerothOperatorRewardsData=nil,nil
    bankShown=true;toggle("on");bankShown=false
end
-- A bank that closes during a mixed burst must not discard real bag changes.
fire("BANKFRAME_OPENED"); bankShown=false; quantity=7; fire("BAG_UPDATE_DELAYED"); tick()
assert(labels[2].text:find("Banks: None"))
local mixed=AzerothOperatorExport
quantity=8; fire("BAG_UPDATE_DELAYED"); fire("BANKFRAME_OPENED"); tick()
assert(AzerothOperatorExport~=mixed and labels[2].text:find("Banks: None"))
-- Logout should honour the same bank-only condition and invalidate its timer.
local beforeFlush=AzerothOperatorExport
bankShown=true
fire("BANKFRAME_OPENED"); fire("PLAYER_LOGOUT")
assert(not next(events))
local flushed=AzerothOperatorExport
assert(flushed~=beforeFlush)
local flushedFile=assert(io.open("logout-bank.lua","wb"))
flushedFile:write('AzerothOperatorExport = "'..flushed..'"\n')
flushedFile:close()
bankShown=false; quantity=9; tick()
assert(AzerothOperatorExport==flushed)
refresh:click()
local priorLogout=AzerothOperatorExport
fire("BANKFRAME_OPENED"); quantity=10; fire("PLAYER_LOGOUT"); tick()
assert(not next(events) and AzerothOperatorExport==priorLogout)
refresh:click()
initial=AzerothOperatorExport
quantity=3; equipped=701
for i=1,12 do fire("BAG_UPDATE_DELAYED"); fire("PLAYER_EQUIPMENT_CHANGED") end
assert(labels[2].text:find("|cffffd100Pending|r",1,true))
assert(initial==AzerothOperatorExport)
local oldReads=reads
combat=true; tick(); fire("BAG_UPDATE_DELAYED")
assert(reads==oldReads and #timers==0)
combat=false; fire("PLAYER_REGEN_ENABLED"); tick()
local latest=AzerothOperatorExport
assert(latest~=initial and wallet==0)
toggle("status"); assert(notice:find("Last capture"))
quantity=4
for _,condition in ipairs({"locked","missing","badCount","identity"}) do
    locked,missing,badCount=condition=="locked",condition=="missing",condition=="badCount"
    name=condition=="identity" and "Other" or "Synthetic"
    fire("BAG_UPDATE_DELAYED"); tick()
    assert(AzerothOperatorExport==latest, condition)
end
name="Synthetic"
fire("PLAYER_EQUIPMENT_CHANGED"); refresh:click(); tick()
assert(AzerothOperatorExport==latest and not next(events))
toggle("on"); manual:click(); assert(not next(events) and wallet==0 and labels[2].text:find("|cffaaaaaaOff|r",1,true))
toggle("on"); fire("BAG_UPDATE_DELAYED")
includeWallet:click()
local explicit=AzerothOperatorExport
assert(wallet>0 and not next(events))
quantity=5; tick(); assert(AzerothOperatorExport==explicit)
toggle("on"); quantity=6; fire("BAG_UPDATE_DELAYED"); fire("PLAYER_LOGOUT"); tick()
assert(not next(events))
-- This control shares both original toggles, without changing their separate lifetimes.
do
    local play,meter=buttons[18],buttons[13]
    local previous,paid=AzerothOperatorExport,wallet
    assert(play.text=="Start bags + fights")
    play.scripts.OnEnter(play)
    assert(GameTooltip.hint:find("without wallet"))
    play:click()
    assert(labels[3].text:find("Enable") and not next(events))
    local original,exists=CreateFrame,C_Item.DoesItemExist
    local observer
    function CreateFrame()
        observer=widget()
        -- The inventory observer already exists. Keep its registrations independent.
        observer.RegisterEvent,observer.UnregisterAllEvents=noop,noop
        return observer
    end
    C_Item.DoesItemExist=function(loc) return loc=="worn16" or loc=="0/1" end
    UnitAffectingCombat=function() return combat end
    AzerothOperatorMeterReady=true
    play:click()
    assert(labels[3].text:find("recorder unavailable") and not next(events))
    CombatLogGetCurrentEventInfo=noop
    combat=true; play:click(); combat=false
    assert(not observer and AzerothOperatorExport==previous)
    rejectedEvent="BAG_UPDATE_DELAYED"; play:click(); rejectedEvent=nil
    assert(labels[3].text:find("Inventory unavailable") and not next(events))
    assert(not observer.scripts.OnEvent and AzerothOperatorExport==previous)
    locked=true; play:click()
    assert(not observer.scripts.OnEvent and not next(events) and AzerothOperatorExport==previous)
    meter:click()
    local active=observer
    assert(play.text=="Add inventory refresh")
    play:click()
    assert(observer==active and active.scripts.OnEvent and not next(events))
    locked=false; play:click()
    assert(events.BAG_UPDATE_DELAYED and play.text=="Stop bags + fights" and observer==active)
    meter:click()
    assert(play.text=="Add fight recorder" and not active.scripts.OnEvent)
    local before=reads
    play:click()
    assert(observer.scripts.OnEvent and reads==before and play.text=="Stop bags + fights")
    play:click()
    assert(not observer.scripts.OnEvent and not next(events))
    play:click()
    assert(events.PLAYER_LOGOUT and observer.scripts.OnEvent and play.text=="Stop bags + fights")
    play:click()
    assert(not next(events) and not observer.scripts.OnEvent and wallet==paid)
    -- Replay world entry on the packaged panel as if the client restored the variable.
    local function login(mode)
        AzerothOperatorAutoStart=mode
        panel.scripts.OnEvent(panel,"PLAYER_ENTERING_WORLD")
    end
    remember:click()
    assert(not AzerothOperatorAutoStart)
    login("Invalid")
    assert(#timers==0 and remember.text=="Remember")
    login("Both")
    assert(remember.text=="Auto: Both")
    combat=true; tick()
    assert(events.PLAYER_REGEN_ENABLED and not observer.scripts.OnEvent)
    combat=false; fire("PLAYER_REGEN_ENABLED"); tick()
    assert(observer.scripts.OnEvent and events.BAG_UPDATE_DELAYED and wallet==paid)
    assert(play.text=="Stop bags + fights")
    meter:click()
    assert(remember.text=="Auto: Bags" and not observer.scripts.OnEvent)
    fire("PLAYER_LOGOUT")
    assert(AzerothOperatorAutoStart=="Bags")
    login(AzerothOperatorAutoStart)
    tick()
    assert(events.BAG_UPDATE_DELAYED and not observer.scripts.OnEvent)
    manual:click()
    assert(not AzerothOperatorAutoStart and not next(events))
    play:click(); remember:click()
    assert(AzerothOperatorAutoStart=="Both")
    remember:click()
    assert(not AzerothOperatorAutoStart and events.BAG_UPDATE_DELAYED and observer.scripts.OnEvent)
    remember:click(); refresh:click()
    assert(AzerothOperatorAutoStart=="Fights")
    meter:click()
    assert(not AzerothOperatorAutoStart)
    login("Fights")
    remember:click(); tick()
    assert(not observer.scripts.OnEvent and not next(events))
    login("Both"); manual:click(); tick()
    assert(observer.scripts.OnEvent and not next(events) and AzerothOperatorAutoStart=="Fights")
    meter:click()
    local previous=AzerothOperatorExport
    locked=true; login("Both"); tick(); locked=false
    assert(observer.scripts.OnEvent and not next(events) and AzerothOperatorExport==previous)
    meter:click(); remember:click()
    assert(not AzerothOperatorAutoStart)
    AzerothOperatorMeterReady=nil
    login("Both"); tick()
    assert(events.BAG_UPDATE_DELAYED and not observer.scripts.OnEvent and wallet==paid)
    refresh:click(); remember:click()
    assert(not next(events) and not AzerothOperatorAutoStart)
    CreateFrame,C_Item.DoesItemExist=original,exists
    AzerothOperatorMeterReady,CombatLogGetCurrentEventInfo,UnitAffectingCombat=nil,nil,nil
end
do
    local oldCur=C_CurrencyInfo
    C_CurrencyInfo={GetCurrencyListSize=function() return 0 end,GetCurrencyListInfo=function() error("should not read") end}
    local cur=AO.collectors.currency_balances()
    assert(cur.coverage=="visible_currency_ids_only" and type(cur.entries)=="table" and not next(cur.entries))
    C_CurrencyInfo=oldCur
end
do
    local oldFrame,oldProf,oldTrade,oldEnum=ProfessionsFrame,Professions,C_TradeSkillUI,Enum
    local spellReads=0
    Enum={TradeskillRecipeType={Item=1,Enchant=2}}
    ProfessionsFrame={CraftingPage={IsVisible=function() return true end,SchematicForm={}}}
    Professions={InLocalCraftingMode=function() return true end,
        IsViewingExternalCraftingList=function() return false end,
        GetProfessionInfo=function() return {professionID=164} end}
    C_TradeSkillUI={IsNPCCrafting=function() return false end,IsDataSourceChanging=function() return false end,
        GetProfessionSpells=function() spellReads=spellReads+1; return {2675} end,
        GetRecipeInfo=function(id) return {recipeID=id,learned=true} end,
        GetRecipeSchematic=function(id)
            return {recipeID=id,isRecraft=false,recipeType=1,
                reagentSlotSchematics={{required=true,reagents={{itemID=2840}},variableQuantities={},quantityRequired=5}}}
        end}
    local sp=AO.collectors.profession_spells()
    assert(spellReads==2)
    local mats=AO.collectors.profession_recipe_materials(sp)
    assert(spellReads==3 and mats.entries["2675"].reagents["2840"]==5)
    local standalone=AO.collectors.profession_recipe_materials()
    assert(spellReads==5 and standalone.entries["2675"].reagents["2840"]==5)
    ProfessionsFrame,Professions,C_TradeSkillUI,Enum=oldFrame,oldProf,oldTrade,oldEnum
end
do
    local oldQL,oldTom,oldDB,oldLoader=C_QuestLog,TomTom,LibQuestieDB,QuestieLoader
    C_QuestLog={
        GetNumQuestLogEntries=function() return 1 end,
        GetInfo=function() return {isHeader=false,questID=1,title="Quest 1"} end,
        ReadyForTurnIn=function() return true end,IsFailed=function() return false end,
    }
    LibQuestieDB={
        RequireContract=function(n) return n==1 end,
        ModeIndicator={GetStatus=function() return {mode="source",expansion="Forever",contractVersion=4} end},
        Quest={Exists=function() return true end,Get=function(_,k) if k=="finishedBy" then return {{1},{}} end end},
        Npc={Exists=function() return true end,Get=function(_,k) assert(k=="spawns"); return {[331]={{20,42,0}}} end},
    }
    local gotUid,gotDist,gotTitle
    TomTom={AddWaypoint=function() return true end,
        SetCrazyArrow=function(_,uid,dist,title) gotUid,gotDist,gotTitle=uid,dist,title end}
    QuestieLoader=nil
    assert(realNextTurnIn():find("No single",1,true))
    local zones={GetUiMapIdByAreaId=function() return 1440 end,GetAreaIdByUiMapId=function() return 331 end}
    QuestieLoader={ImportModule=function(_,key) assert(key=="ZoneDB"); return zones end}
    assert(realNextTurnIn()=="TomTom: Quest 1" and gotUid==true and gotDist==nil and gotTitle=="AO - Quest 1")
    C_QuestLog,TomTom,LibQuestieDB,QuestieLoader=oldQL,oldTom,oldDB,oldLoader
end
io.write('AzerothOperatorExport = "'..AzerothOperatorExport..'"\n')
