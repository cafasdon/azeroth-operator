-- Export and menu. The Forever gear adapter accepts no external commands.
local addonName, AO = ...
local hexByte = {}
for byte = 0, 255 do
    hexByte[string.char(byte)] = string.format('%02x', byte)
end
local function escape(value)
    return '"' .. value:gsub('[%z\1-\31\\"]', function(c)
        return string.format('\\u%04x', string.byte(c))
    end) .. '"'
end

local function json(value, encoded)
    assert(not issecretvalue or not issecretvalue(value), "Restricted value")
    local kind = type(value)
    if kind == "string" then return escape(value) end
    if kind == "number" then
        assert(value == value and value ~= math.huge and value ~= -math.huge, "Invalid number")
        -- Lua 5.1 tostring rounds large integers and may emit an exponent.
        if value%1==0 and math.abs(value)<=9007199254740991 then
            return string.format('%.0f', value)
        end
        return tostring(value)
    end
    if kind == "boolean" then return tostring(value) end
    if kind == "nil" then return "null" end
    assert(kind == "table", "Unsupported export value")
    if encoded and encoded[value] then return encoded[value] end
    local parts = {}
    -- Export objects only; slot maps avoid sparse-array ambiguity.
    for key, entry in pairs(value) do
        assert(type(key) == "string", "Export keys must be strings")
        parts[#parts + 1] = escape(key) .. ':' .. json(entry, encoded)
    end
    table.sort(parts)
    return '{' .. table.concat(parts, ',') .. '}'
end

local function payloadMark(text)
    local byte = string.byte
    local a,b,c,d = 17,31,47,61
    for i = 1, #text do
        local n = byte(text, i)
        a = (a * 257 + n) % 2147483647
        b = (b * 263 + n) % 2147483629
        c = (c * 269 + n) % 2147483587
        d = (d * 271 + n) % 2147483579
    end
    return string.format("%08x%08x%08x%08x", a, b, c, d)
end

local lastCapture, redraw
local capturedBanks = "None"
-- The optional Rewards store also carries the last four merchant observations.
-- Leave the character export untouched when only a merchant window changes.
local shopOwner, shopVisits, rewardHex, shopCapture
-- A changing current value can prevent a stable primary-power pair.
-- Record only a public, stable displayed maximum for mana users.
local function manaLimit()
    local function number(value)
        assert((not issecretvalue or not issecretvalue(value)) and type(value)=="number")
        return value
    end
    assert(not InCombatLockdown() and number(UnitPowerType("player"))==0)
    local maximum=number(UnitPowerMax("player",0))
    assert(maximum>=1 and maximum<=100000 and maximum%1==0)
    assert(number(UnitPowerMax("player",0))==maximum)
    assert(number(UnitPowerType("player"))==0 and not InCombatLockdown())
    return maximum
end

-- Keep positive completion flags separate from the active quest log.
-- Missing or partial history must never establish that a quest is available.
local function questHistory()
    assert(not InCombatLockdown())
    local modern = C_QuestLog and C_QuestLog.GetAllCompletedQuestIDs
    local rows
    if modern then
        rows = modern()
    elseif GetQuestsCompleted then
        local target = {}
        rows = GetQuestsCompleted(target) or target
    else
        return
    end
    local function public(v)
        assert(not issecretvalue or not issecretvalue(v))
        return v
    end
    assert(type(public(rows))=="table")
    local ids,seen = {},{}
    for key,value in pairs(rows) do
        assert(#ids < 16000)
        public(key)
        public(value)
        local id = key
        if modern then
            assert(type(key)=="number" and key>=1 and key<=16000 and key%1==0)
            id = value
        else
            assert(value==true)
        end
        assert(type(id)=="number" and id%1==0 and id>=1 and id<=4294967295 and not seen[id])
        seen[id]=true
        ids[#ids+1]=string.format("%.0f",id)
    end
    if #ids>0 and not InCombatLockdown() then return table.concat(ids,",") end
end

local function publishStores(visitsList)
    local activeVisits = visitsList or shopVisits
    local value = rewardHex
    if activeVisits and (#activeVisits > 0 or shopOwner.mana or shopOwner.labels or shopOwner.completed) then
        local visits = {}
        for i,visit in ipairs(activeVisits) do visits[tostring(i)] = visit end
        local store = {character=shopOwner.character,client=shopOwner.client,
            captured=shopOwner.captured,export=shopOwner.export,visits=visits,mana=shopOwner.mana,
            labels=shopOwner.labels,completed=shopOwner.completed}
        local payload = json(store)
        if #payload>160000 and store.completed then
            store.completed=nil
            if #activeVisits==0 and not store.mana and not store.labels then
                AzerothOperatorRewardsData=value
                return
            end
            payload=json(store)
        end
        if #payload>160000 and store.labels then
            store.labels=nil
            payload=json(store)
        end
        assert(#payload <= 160000)
        value = (value or "") .. ":" .. payload:gsub(".",hexByte)
    end
    AzerothOperatorRewardsData = value
end

local function rememberShop(rows, capturedAt, targetVisits)
    local list = targetVisits or shopVisits
    local entries = {}
    for slot,row in pairs(rows) do
        if row.item_id then
            local item = {id=row.item_id}
            if row.available == -1 and row.extended_cost == false then
                item.size,item.price = row.bundle_size,row.price_copper
            end
            entries[slot] = item
        end
    end
    if not next(entries) then return end
    local visit = {at=capturedAt or GetServerTime(),entries=entries}
    local ok,point=pcall(AO.collectors.player_map_position)
    if ok and point and (point.x>0 or point.y>0) then
        visit.place={map=point.map_id,x=math.floor(point.x*1000000+0.5),y=math.floor(point.y*1000000+0.5)}
    end
    if #list>0 and json(list[#list].entries)==json(entries) then
        list[#list] = visit
    else
        table.insert(list,visit)
        if #list>4 then table.remove(list,1) end
    end
end
local function updatePanel()
    if redraw then pcall(redraw) end
end
local function capture(includeWallet, beforePublish)
    assert(not InCombatLockdown(), "Export unavailable in combat")
    local version, build, _, interface = GetBuildInfo()
    assert(AO.family and AO.variant, "Client adapter missing")
    assert(not AO.interface or AO.interface == interface, "Client interface changed; rebuild package")
    local sections = {}
    -- Reuse only successful section encodings within this synchronous capture.
    local encoded = {}
    local unavailable = {}
    local sectionNames={"equipment", "bags", "stats", "talents", "macros", "bindings", "action_bars", "professions", "quests", "currencies", "achievements", "operation_receipts", "binding_state", "action_bar_observation", "equipment_sets"}
    if AO.family=="forever" then
        table.insert(sectionNames,3,"bag_item_cooldowns")
        sectionNames[#sectionNames+1]="loot_window"
        sectionNames[#sectionNames+1]="player_trade_offer"
        sectionNames[#sectionNames+1]="player_pvp_progression"
        sectionNames[#sectionNames+1]="group_context"
        sectionNames[#sectionNames+1]="owned_auctions"
        sectionNames[#sectionNames+1]="battlefield_queue_slots"
        sectionNames[#sectionNames+1]="player_life_state"
        sectionNames[#sectionNames+1]="player_pvp_flags"
        sectionNames[#sectionNames+1]="player_map_position"
        sectionNames[#sectionNames+1]="character_bank"
        sectionNames[#sectionNames+1]="account_bank"
        sectionNames[#sectionNames+1]="selected_recipe"
        sectionNames[#sectionNames+1]="tracked_recipes"
        sectionNames[#sectionNames+1]="profession_recipe_view"
        sectionNames[#sectionNames+1]="profession_spells"
        sectionNames[#sectionNames+1]="profession_recipe_materials"
        sectionNames[#sectionNames+1]="recipe_item_sources"
        sectionNames[#sectionNames+1]="quest_giver_references"
        sectionNames[#sectionNames+1]="mail_attachments"
        sectionNames[#sectionNames+1]="mail_funds"
        sectionNames[#sectionNames+1]="pet_collection_view"
        sectionNames[#sectionNames+1]="reputation"
        sectionNames[#sectionNames+1]="currency_balances"
        sectionNames[#sectionNames+1]="tracked_achievements"
        sectionNames[#sectionNames+1]="experience"
        sectionNames[#sectionNames+1]="player_resources"
        sectionNames[#sectionNames+1]="player_auras"
        sectionNames[#sectionNames+1]="gossip_quests"
        sectionNames[#sectionNames+1]="gossip_options"
        sectionNames[#sectionNames+1]="spellbook"
        sectionNames[#sectionNames+1]="flight_map"
        sectionNames[#sectionNames+1]="durability_alerts"
        sectionNames[#sectionNames+1]="equipment_durability"
        sectionNames[#sectionNames+1]="weapon_enchants"
        sectionNames[#sectionNames+1]="repair_quote"
        sectionNames[#sectionNames+1]="merchant_stock"
        sectionNames[#sectionNames+1]="merchant_buyback"
        sectionNames[#sectionNames+1]="trainer_services"
        sectionNames[#sectionNames+1]="pet_care"
        sectionNames[#sectionNames+1]="pet_action_bar"
        sectionNames[#sectionNames+1]="mount_collection"
        sectionNames[#sectionNames+1]="toy_collection_view"
        sectionNames[#sectionNames+1]="saved_instances"
        sectionNames[#sectionNames+1]="saved_world_bosses"
        sectionNames[#sectionNames+1]="skill_lines"
        sectionNames[#sectionNames+1]="bag_capacity"
        sectionNames[#sectionNames+1]="instance_context"
        if includeWallet then sectionNames[#sectionNames+1]="wallet" end
    end
    for _, name in ipairs(sectionNames) do
        local collector = AO.collectors and AO.collectors[name]
        if collector then
            local input = (name=="pet_care" or name=="bag_item_cooldowns") and sections.bags
                or name=="profession_recipe_materials" and sections.profession_spells
                or name=="recipe_item_sources" and sections.profession_recipe_materials or nil
            if name=="quest_giver_references" then input=sections.quests end
            local ok, data = pcall(collector, input)
            if ok and data then
                local serializable, text = pcall(json, data)
                if serializable then
                    sections[name] = data
                    encoded[data] = text
                else unavailable[name] = "restricted_or_unserializable" end
            else unavailable[name] = "api_unavailable_or_failed" end
        else unavailable[name] = "collector_not_implemented" end
    end
    local capturedAt = GetServerTime()
    local snapshot = {
        schema_version = 1, source = "addon",
        captured_at = date("!%Y-%m-%dT%H:%M:%SZ", capturedAt),
        client = {family = AO.family, variant = AO.variant, build = tostring(build), interface = interface},
        character = {name = UnitName("player"), realm = GetRealmName()}, sections = sections, unavailable = unavailable
    }
    local payload = json(snapshot, encoded)
    assert(#payload <= 4 * 1024 * 1024, "Export too large")
    if beforePublish and beforePublish(snapshot, encoded) == false then return nil end
    local rewardsEnabled = AO.family=="forever" and AO.variant=="live" and interface==16001 and AzerothOperatorRewardsReady==true
    local exportMark = rewardsEnabled and payloadMark(payload) or nil
    local hexExport = payload:gsub('.', hexByte)
    AzerothOperatorExport = hexExport
    if rewardsEnabled then
        local rewardsOK = pcall(function()
            local ok,result=pcall(AO.RewardSnapshot,snapshot,json,hexByte)
            rewardHex=ok and result or nil
            if not shopOwner or shopOwner.character.name~=snapshot.character.name
                or shopOwner.character.realm~=snapshot.character.realm then shopVisits={} end
            shopOwner={character=snapshot.character,client=snapshot.client,captured=snapshot.captured_at,export=exportMark}
            if not (sections.player_resources and sections.player_resources.primary_power) then
                local readable,maximum=pcall(manaLimit)
                if readable then shopOwner.mana=maximum end
            end
            local readable,labels=pcall(AO.AchievementLabels,sections.tracked_achievements)
            if readable then shopOwner.labels=labels end
            local historyOK,completed=pcall(questHistory)
            if historyOK then shopOwner.completed=completed end
            shopCapture=AzerothOperatorExport
            local candidate={}
            for i,visit in ipairs(shopVisits or {}) do candidate[i]=visit end
            if sections.merchant_stock then pcall(rememberShop,sections.merchant_stock,capturedAt,candidate) end
            if pcall(publishStores,candidate) then
                shopVisits=candidate
            elseif not pcall(publishStores,shopVisits) then
                shopVisits={}
                AzerothOperatorRewardsData=rewardHex
            end
        end)
        if not rewardsOK then
            shopOwner,shopVisits,shopCapture,rewardHex=nil,nil,nil,nil
            AzerothOperatorRewardsData=nil
        end
    else
        shopOwner,shopVisits,shopCapture=nil,nil,nil
    end
    lastCapture = snapshot.captured_at
    capturedBanks = sections.character_bank and (sections.account_bank and "Both" or "Character")
        or (sections.account_bank and "Account" or "None")
    return snapshot
end

local function stopInventory() end
function AO.Capture(includeWallet)
    stopInventory(true)
    return capture(includeWallet)
end

local function manualExport(message)
    local ok, result = pcall(AO.Capture, message == "wallet")
    updatePanel()
    if ok then
        print("Azeroth Operator: snapshot captured. Reload the interface or log out to save it to disk.")
    else
        print("Azeroth Operator: export failed; previous snapshot retained. " .. tostring(result))
    end
    return ok
end

if AO.family == "forever" then
    -- Only explicit Remember clicks persist a mode. Never save wallet permission.
    local function preference()
        local mode=AzerothOperatorAutoStart
        if mode=="Bags" or mode=="Fights" or mode=="Both" then return mode end
    end
    local function forget(part)
        local mode=preference()
        if mode==part then AzerothOperatorAutoStart=nil
        elseif mode=="Both" then AzerothOperatorAutoStart=part=="Bags" and "Fights" or "Bags" end
    end
    local session, frame
    local function notice(message) print("Azeroth Operator: " .. message) end
    stopInventory = function(manual)
        if manual then forget("Bags") end
        session = nil
        if frame then frame:UnregisterAllEvents() end
    end

    local function itemReady(item)
        assert(type(item.item_id) == "number" and item.item_id > 0 and item.item_id % 1 == 0)
        assert(type(item.link) == "string" and #item.link > 0 and #item.link <= 4096)
        assert(C_Item.GetItemInfoInstant(item.link) == item.item_id)
    end

    local function checkInventory(state, snapshot)
        local s = snapshot.sections
        assert(s.stats and s.stats.level > 0 and s.stats.class and s.stats.race)
        assert(s.bags and s.equipment and s.bag_capacity)
        local last = NUM_TOTAL_EQUIPPED_BAG_SLOTS or NUM_BAG_SLOTS or 4
        for bag = 0, last do
            local slots, capacity = s.bags[tostring(bag)], s.bag_capacity[tostring(bag)]
            assert(C_Container.GetContainerNumSlots(bag) == capacity.total_slots)
            local occupied = 0
            for slot = 1, capacity.total_slots do
                local item = slots[tostring(slot)]
                local info = C_Container.GetContainerItemInfo(bag, slot)
                if item then
                    itemReady(item)
                    assert(item.count > 0 and item.count % 1 == 0)
                    assert(info and not info.isLocked and info.itemID == item.item_id
                        and info.stackCount == item.count and info.hyperlink == item.link)
                    occupied = occupied + 1
                else assert(not info) end
            end
            assert(occupied + capacity.free_slots == capacity.total_slots)
        end
        for slot = 1, 19 do
            local item = s.equipment[tostring(slot)]
            if item then
                itemReady(item)
                assert(GetInventoryItemLink("player", slot) == item.link)
            end
            assert(GetInventoryItemID("player", slot) == (item and item.item_id))
        end
        assert(session == state and state.previous == AzerothOperatorExport and not InCombatLockdown())
        assert(snapshot.character.name == state.name and snapshot.character.realm == state.realm
            and UnitName("player") == state.name and GetRealmName() == state.realm)
    end

    local function refresh(state, bankOnly)
        assert(session == state and state.previous == AzerothOperatorExport and not InCombatLockdown())
        assert(UnitName("player") == state.name and GetRealmName() == state.realm)
        local signature
        local result = capture(false, function(snapshot, encoded)
            checkInventory(state, snapshot)
            local s = snapshot.sections
            local hasChar, hasAcct = s.character_bank ~= nil, s.account_bank ~= nil
            local banks = hasChar and (hasAcct and "Both" or "Character")
                or (hasAcct and "Account" or nil)
            signature = {bags=encoded[s.bags], gear=encoded[s.equipment], capacity=encoded[s.bag_capacity],
                banks=banks, char=hasChar, acct=hasAcct}
            local previous = state.banked
            local unchanged = previous and not state.turnedIn and previous.bags == signature.bags
                and previous.gear == signature.gear and previous.capacity == signature.capacity
            if banks then
                if previous and ((previous.char and not hasChar) or (previous.acct and not hasAcct)) then
                    assert(not bankOnly, "Incomplete bank capture")
                    if unchanged then return false end
                end
                return true
            end
            -- Opening the bank alone never replaces an export with a bankless one.
            assert(not bankOnly, "No readable bank tabs")
            -- Closing a bank can coincide with a bag notification. Preserve the
            -- whole prior export if all three carried sections are identical.
            if unchanged then return false end
            signature = nil
        end)
        if not result then return end
        state.turnedIn = false
        state.banked = signature
        state.previous, state.last, state.failed = AzerothOperatorExport, result.captured_at, false
    end

    local function schedule(state)
        if state.pending or InCombatLockdown() then return end
        state.pending = true
        -- Coalesce bursts into one capture. Do not poll or retry incomplete data.
        C_Timer.After(5, function()
            if session ~= state then return end
            state.pending = false
            if InCombatLockdown() then return end
            local bankOnly = state.bankOnly
            state.dirty, state.bankOnly = false, false
            if not pcall(refresh, state, bankOnly) then
                if not state.failed then
                    notice(bankOnly and "Bank capture incomplete. Previous capture retained. Reopen the bank and keep it open."
                        or "Inventory incomplete. Previous capture retained. Check the Azeroth button.")
                end
                state.failed = true
            end
            updatePanel()
        end)
    end

    local function enable()
        assert(not InCombatLockdown() and C_Timer and type(C_Timer.After) == "function")
        local state = {name=UnitName("player"), realm=GetRealmName(), previous=AzerothOperatorExport}
        assert(type(state.name) == "string" and #state.name > 0 and type(state.realm) == "string" and #state.realm > 0)
        frame = frame or CreateFrame("Frame")
        frame:SetScript("OnEvent", function(_, event)
            if not session then return end
            if event=="MERCHANT_SHOW" or event=="MERCHANT_UPDATE" then
                local state=session
                if state.shopPending or InCombatLockdown() then return end
                state.shopPending=true
                C_Timer.After(0.5,function()
                    state.shopPending=false
                    if session~=state or InCombatLockdown() then return end
                    pcall(function()
                        assert(shopOwner and shopCapture==AzerothOperatorExport and AzerothOperatorRewardsReady==true)
                        assert(state.name==UnitName("player") and state.realm==GetRealmName())
                        local stock=AO.collectors.merchant_stock()
                        assert(json(stock)==json(AO.collectors.merchant_stock()))
                        local candidate={}
                        for i,visit in ipairs(shopVisits or {}) do candidate[i]=visit end
                        rememberShop(stock,nil,candidate)
                        publishStores(candidate)
                        shopVisits=candidate
                        updatePanel()
                    end)
                end)
                return
            end
            if event == "PLAYER_LOGOUT" then
                -- The player initiated this save. Cover the debounce interval
                -- only when the inventory is still accessible outside combat.
                if session.dirty and not InCombatLockdown() then pcall(refresh, session, session.bankOnly) end
                stopInventory()
                updatePanel()
                return
            end
            if event == "QUEST_TURNED_IN" then session.turnedIn=true end
            if event ~= "PLAYER_REGEN_ENABLED" then
                -- A real bag or equipment change takes priority in a mixed burst.
                if not session.dirty then
                    session.bankOnly = event == "BANKFRAME_OPENED"
                    session.dirty = true
                    updatePanel()
                elseif event ~= "BANKFRAME_OPENED" then
                    session.bankOnly = false
                end
            end
            if session.dirty then schedule(session) end
        end)
        assert(frame:RegisterEvent("BANKFRAME_OPENED") ~= false)
        if AO.variant=="live" and AO.interface==16001 and AzerothOperatorRewardsReady==true then
            if C_QuestLog and C_QuestLog.GetAllCompletedQuestIDs or GetQuestsCompleted then
                pcall(frame.RegisterEvent,frame,"QUEST_TURNED_IN")
            end
            assert(frame:RegisterEvent("MERCHANT_SHOW") ~= false)
            assert(frame:RegisterEvent("MERCHANT_UPDATE") ~= false)
        end
        assert(frame:RegisterEvent("BAG_UPDATE_DELAYED") ~= false)
        assert(frame:RegisterEvent("PLAYER_EQUIPMENT_CHANGED") ~= false)
        assert(frame:RegisterEvent("PLAYER_REGEN_ENABLED") ~= false)
        assert(frame:RegisterEvent("PLAYER_LOGOUT") ~= false)
        session = state
        refresh(state)
    end

    SLASH_AZEROTHOPERATORINVENTORY1 = "/aoinventory"
    local function toggle(message)
        if message == "on" then
            stopInventory()
            if pcall(enable) then
                notice("Inventory refresh on this session. Full snapshots exclude wallet. Reload or log out to save.")
            else
                stopInventory()
                notice("Inventory refresh unavailable. Previous capture retained. Try again outside combat.")
            end
        elseif message == "off" then
            stopInventory(true)
            notice("Inventory refresh off. Last capture retained.")
        elseif session then
            local status = session.dirty and "pending" or session.failed and "incomplete" or "current session"
            notice("Inventory refresh on (" .. status .. "). Last capture " .. session.last .. ". /aoinventory off to stop.")
        else
            notice("Off. /aoinventory on takes a full export without wallet now and after inventory changes until reload or logout.")
        end
        updatePanel()
    end
    SlashCmdList.AZEROTHOPERATORINVENTORY = toggle

    -- Keep the data path usable even on a client without the expected UI.
    local function createPanel(entered)
        if not CreateFrame or not UIParent or InCombatLockdown() then return end
        local function playSound(key)
            if type(PlaySound) ~= "function" then return end
            local id = SOUNDKIT and SOUNDKIT[key]
            if id then pcall(PlaySound, id) end
        end
        local function hookScript(widget, event, fn)
            if type(widget.HookScript) == "function" then
                widget:HookScript(event, fn)
                return
            end
            local prev = widget.aoHooks and widget.aoHooks[event]
                or (type(widget.GetScript) == "function" and widget:GetScript(event))
            widget.aoHooks = widget.aoHooks or {}
            local wrapped = function(...)
                if prev then prev(...) end
                fn(...)
            end
            widget.aoHooks[event] = wrapped
            widget:SetScript(event, wrapped)
        end
        local function registerSpecial(name)
            if type(UISpecialFrames) ~= "table" or type(name) ~= "string" then return end
            for _, existing in ipairs(UISpecialFrames) do
                if existing == name then return end
            end
            UISpecialFrames[#UISpecialFrames + 1] = name
        end
        local function applyPortrait(frame, texturePath)
            local portrait = (frame.PortraitContainer and frame.PortraitContainer.portrait) or frame.portrait
            if type(frame.SetPortraitToAsset) == "function" then
                if pcall(frame.SetPortraitToAsset, frame, texturePath) then return true end
            end
            if portrait and type(SetPortraitToTexture) == "function" then
                if pcall(SetPortraitToTexture, portrait, texturePath) then return true end
            end
            if type(frame.SetPortraitTextureRaw) == "function" then
                if pcall(frame.SetPortraitTextureRaw, frame, texturePath) then
                    if portrait and type(portrait.SetTexCoord) == "function" then
                        portrait:SetTexCoord(0.08, 0.92, 0.08, 0.92)
                    end
                    local host = frame.PortraitContainer or frame
                    if portrait and type(host.CreateMaskTexture) == "function" and type(portrait.AddMaskTexture) == "function" then
                        local mask = host:CreateMaskTexture()
                        mask:SetAllPoints(portrait)
                        mask:SetTexture("Interface\\CharacterFrame\\TempPortraitAlphaMask", "CLAMPTOBLACKADDITIVE", "CLAMPTOBLACKADDITIVE")
                        portrait:AddMaskTexture(mask)
                    end
                    return true
                end
            end
            if portrait and type(portrait.SetTexture) == "function" then
                portrait:SetTexture(texturePath)
                return true
            end
            return false
        end
        local function movable(widget)
            widget:SetMovable(true)
            widget:SetClampedToScreen(true)
            widget:EnableMouse(true)
            widget:RegisterForDrag("LeftButton")
            widget:SetScript("OnDragStart", function(self)
                if not InCombatLockdown() then
                    self.aoMoving = true
                    self:StartMoving()
                end
            end)
            widget:SetScript("OnDragStop", function(self)
                self.aoMoving = false
                self:StopMovingOrSizing()
            end)
            hookScript(widget, "OnHide", function()
                if widget.aoMoving then
                    widget.aoMoving = false
                    widget:StopMovingOrSizing()
                end
            end)
        end
        local function createNativeWindow(name, parent, width, height, titleText, portraitIcon, openSound, closeSound)
            local ok, win = pcall(CreateFrame, "Frame", name, parent, "PortraitFrameTemplate")
            if not ok or not win then
                win = CreateFrame("Frame", name, parent)
            end
            win:Hide()
            win:SetSize(width, height)
            win:SetFrameStrata("DIALOG")
            if type(win.SetToplevel) == "function" then win:SetToplevel(true) end
            local hasNativeTitle = false
            if type(win.SetTitle) == "function" then
                hasNativeTitle = pcall(win.SetTitle, win, titleText)
            elseif win.TitleText and type(win.TitleText.SetText) == "function" then
                win.TitleText:SetText(titleText)
                hasNativeTitle = true
            end
            win.aoHasNativeTitle = hasNativeTitle
            applyPortrait(win, portraitIcon)
            -- Preserve Blizzard's native PortraitFrameTemplate art; paint a clean fallback only when Bg is absent.
            if not win.Bg then
                local bg = win:CreateTexture(nil, "BACKGROUND")
                bg:SetAllPoints()
                bg:SetColorTexture(0.09, 0.08, 0.07, 0.96)
                local leather = win:CreateTexture(nil, "BACKGROUND", nil, 1)
                leather:SetAllPoints()
                leather:SetTexture("Interface\\DialogFrame\\UI-DialogBox-Background")
                leather:SetAlpha(0.85)
                local rim = win:CreateTexture(nil, "BORDER")
                rim:SetPoint("TOPLEFT", win, "TOPLEFT", 0, 0)
                rim:SetSize(width, 2)
                rim:SetColorTexture(0.72, 0.56, 0.30, 1)
            end
            movable(win)
            -- Drag bar across the Blizzard title bar (between portrait and CloseButton) so native header drag works.
            local dragBar = CreateFrame("Frame", nil, win)
            dragBar:SetPoint("TOPLEFT", win, "TOPLEFT", 58, 0)
            dragBar:SetPoint("TOPRIGHT", win, "TOPRIGHT", -30, 0)
            dragBar:SetSize(width - 88, 24)
            dragBar:EnableMouse(true)
            dragBar:RegisterForDrag("LeftButton")
            dragBar:SetScript("OnDragStart", function()
                if not InCombatLockdown() then
                    win.aoMoving = true
                    win:StartMoving()
                end
            end)
            dragBar:SetScript("OnDragStop", function()
                win.aoMoving = false
                win:StopMovingOrSizing()
            end)
            local base = type(win.GetFrameLevel) == "function" and win:GetFrameLevel() or 1
            local content = CreateFrame("Frame", nil, win)
            content:SetAllPoints()
            if type(content.SetFrameLevel) == "function" then content:SetFrameLevel(base + 4) end
            if type(dragBar.SetFrameLevel) == "function" then dragBar:SetFrameLevel(base + 6) end
            if win.CloseButton then
                if type(win.CloseButton.SetFrameLevel) == "function" and type(win.CloseButton.GetFrameLevel) == "function" then
                    if win.CloseButton:GetFrameLevel() <= base + 6 then
                        win.CloseButton:SetFrameLevel(base + 8)
                    end
                end
                -- Override HideParentPanel -> HideUIPanel so clicking X stays combat-safe on non-UIPanel frames.
                if type(win.CloseButton.SetScript) == "function" then
                    win.CloseButton:SetScript("OnClick", function() win:Hide() end)
                end
            end
            win.aoContent = content
            win.aoBaseLevel = base
            win.aoDragBar = dragBar
            registerSpecial(name)
            hookScript(win, "OnShow", function() playSound(openSound or "IG_CHARACTER_INFO_OPEN") end)
            hookScript(win, "OnHide", function() playSound(closeSound or "IG_CHARACTER_INFO_CLOSE") end)
            return win, content
        end
        local function addDivider(parent, y, width)
            local line = parent:CreateTexture(nil, "ARTWORK")
            line:SetSize(width or 296, 8)
            line:SetPoint("TOP", parent, "TOP", 0, y)
            line:SetTexture("Interface\\Common\\UI-TooltipDivider-Transparent")
            line:SetAlpha(0.85)
            return line
        end
        local function addInset(win, topY, h)
            local ok, box = pcall(CreateFrame, "Frame", nil, win, "InsetFrameTemplate")
            if not ok or not box then
                box = CreateFrame("Frame", nil, win)
            end
            local winW = (type(win.GetWidth) == "function" and win:GetWidth()) or 344
            box:SetSize(winW - 20, h)
            box:SetPoint("TOPLEFT", win, "TOPLEFT", 10, topY)
            box:SetPoint("TOPRIGHT", win, "TOPRIGHT", -10, topY)
            if type(box.SetHeight) == "function" then box:SetHeight(h) end
            if type(box.SetFrameLevel) == "function" then box:SetFrameLevel((win.aoBaseLevel or 1) + 1) end
            if not box.Bg and not box.NineSlice then
                local fill = box:CreateTexture(nil, "BACKGROUND")
                fill:SetAllPoints()
                fill:SetColorTexture(0.05, 0.04, 0.035, 0.72)
            end
            return box
        end
        local function addSectionHeading(content, y, text)
            local head = content:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
            head:SetPoint("TOPLEFT", content, "TOPLEFT", 20, y)
            head:SetWidth(300)
            if type(head.SetJustifyH) == "function" then head:SetJustifyH("LEFT") end
            head:SetText(text)
            addDivider(content, y - 13, 304)
            return head
        end
        local function addPlaceholder(editBox, text)
            local hint = editBox:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
            hint:SetPoint("LEFT", editBox, "LEFT", 6, 0)
            hint:SetPoint("RIGHT", editBox, "RIGHT", -6, 0)
            if type(hint.SetJustifyH) == "function" then hint:SetJustifyH("LEFT") end
            hint:SetText(text)
            local function sync()
                local current = editBox:GetText()
                local focused = type(editBox.HasFocus) == "function" and editBox:HasFocus()
                if focused or (current and current ~= "") then hint:Hide() else hint:Show() end
            end
            hookScript(editBox, "OnTextChanged", sync)
            hookScript(editBox, "OnEditFocusGained", function() hint:Hide() end)
            hookScript(editBox, "OnEditFocusLost", sync)
            sync()
            return hint
        end
        local function createTooltipPill(anchor)
            local ok, pill = pcall(CreateFrame, "Frame", nil, anchor, _G and _G.BackdropTemplateMixin and "BackdropTemplate" or nil)
            if not ok or not pill then pill = CreateFrame("Frame", nil, anchor) end
            pill:Hide()
            pill:SetPoint("TOPRIGHT", anchor, "BOTTOMRIGHT", 4, -4)
            if type(pill.SetClampedToScreen) == "function" then pill:SetClampedToScreen(true) end
            pill:SetSize(130, 22)
            if type(pill.SetBackdrop) == "function" then
                pill:SetBackdrop({
                    bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
                    edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border",
                    tile = true, tileSize = 16, edgeSize = 12,
                    insets = { left = 3, right = 3, top = 3, bottom = 3 },
                })
                if type(pill.SetBackdropColor) == "function" then pill:SetBackdropColor(0.06, 0.05, 0.04, 0.92) end
                if type(pill.SetBackdropBorderColor) == "function" then pill:SetBackdropBorderColor(0.76, 0.62, 0.34, 0.95) end
            else
                local fill = pill:CreateTexture(nil, "BACKGROUND")
                fill:SetAllPoints()
                fill:SetColorTexture(0.06, 0.05, 0.04, 0.90)
            end
            return pill
        end
        AO.NativeUI = {
            window = createNativeWindow,
            inset = addInset,
            divider = addDivider,
            heading = addSectionHeading,
            hook = hookScript,
            sound = playSound,
            movable = movable,
            placeholder = addPlaceholder,
            tooltipPill = createTooltipPill,
        }

        -- Compute dynamic vertical layout so every Blizzard InsetFrameTemplate fits cleanly.
        local hasGear = AO.GearPanel ~= nil
        local hasAch = AO.AchievementPanel ~= nil
        local hasMeter = AO.MeterPanel ~= nil
        local width = 344
        local y = -66
        local s1Top = y
        local playY, refreshY, meterY, captureY
        if hasMeter then
            playY, refreshY, meterY, captureY = y - 24, y - 50, y - 76, y - 102
            y = y - 132
        else
            refreshY, captureY = y - 24, y - 50
            y = y - 80
        end
        local s1Height = s1Top - y
        y = y - 6
        local s2Top = y
        local turnInY, pasteY, achY = y - 24, y - 50, y - 76
        y = y - (hasAch and 106 or 80)
        local s2Height = s2Top - y
        y = y - 6
        local s3Top = y
        local gearTopY, planRowY, descY, feedbackY, s3Height
        if hasGear then
            gearTopY = y - 24
            planRowY = y - 76
            descY = y - 134
            feedbackY = y - 194
            s3Height = 234
            y = y - s3Height
        else
            feedbackY = y - 12
            s3Height = 46
            y = y - s3Height
        end
        local footerTipY = y - 6
        local footerBtnY = y - 24
        local height = -footerBtnY + 34

        local panel, content = createNativeWindow(
            "AzerothOperatorPanel", UIParent, width, height,
            "Azeroth Operator", "Interface\\Icons\\INV_Misc_Orb_01",
            "IG_CHARACTER_INFO_OPEN", "IG_CHARACTER_INFO_CLOSE"
        )
        panel:SetPoint("CENTER")

        -- Three Blizzard InsetFrameTemplate recessed stone wells behind the interactive content layer.
        addInset(panel, s1Top, s1Height)
        addInset(panel, s2Top, s2Height)
        addInset(panel, s3Top, s3Height)

        -- Frame action icons cleanly inside standard 22px Blizzard UIPanelButtonTemplate buttons
        -- so icons never overflow the button's metallic border caps.
        local function slot(parent, icon)
            local text = parent:GetFontString()
            text:ClearAllPoints()
            text:SetPoint("LEFT", parent, "LEFT", 24, 0)
            text:SetPoint("RIGHT", parent, "RIGHT", -6, 0)
            local rim = parent:CreateTexture(nil, "BORDER")
            rim:SetSize(16, 16)
            rim:SetPoint("LEFT", parent, "LEFT", 6, 0)
            rim:SetColorTexture(0.55, 0.43, 0.22, 0.95)
            local art = parent:CreateTexture(nil, "ARTWORK")
            art:SetSize(14, 14)
            art:SetPoint("CENTER", rim, "CENTER")
            art:SetTexture("Interface\\Icons\\" .. icon)
            art:SetTexCoord(0.08, 0.92, 0.08, 0.92)
        end
        local icons = {
            ["Inventory refresh"]="INV_Misc_Bag_10", ["Capture now"]="INV_Misc_Book_09",
            ["Include wallet"]="INV_Misc_Coin_01", ["Next turn-in"]="INV_Misc_Map_01", ["Quest help"]="INV_Misc_Book_09",
            ["TomTom Paste"]="INV_Scroll_03", ["Scan bags"]="INV_Misc_Spyglass_03",
            ["Balanced"]="INV_Shield_06", ["Next option"]="INV_Helmet_03",
            ["Equip item"]="INV_Chest_Plate04", ["Match plan"]="INV_Misc_Note_01",
            ["Achievement guide"]="INV_Misc_Head_Dragon_01", ["Record fights"]="Ability_DualWield",
            ["Start bags + fights"]="INV_Misc_Bag_08", ["Remember"]="INV_Misc_PocketWatch_01",
            ["Quest rewards"]="INV_Misc_Gift_01", ["Recipe help"]="Trade_Engineering",
            ["Route book"]="INV_Misc_Book_11", ["Point"]="INV_Misc_Map_01",
            ["Follow"]="INV_Misc_Spyglass_03", ["Map"]="INV_Misc_Map_01",
        }
        local function label(ly, font, text)
            local line = content:CreateFontString(nil, "OVERLAY", font)
            line:SetPoint("TOP", content, "TOP", 0, ly)
            line:SetWidth(302)
            line:SetText(text)
            return line
        end
        -- Preserve core label slot order (1: header, 2: status, 3: feedback, 4: footer, 5: gear description).
        addSectionHeading(content, s1Top - 6, "Session & Capture")
        local status = content:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        if panel.aoHasNativeTitle then
            status:SetPoint("TOPLEFT", content, "TOPLEFT", 64, -27)
            status:SetWidth(268)
        else
            status:SetPoint("TOPLEFT", content, "TOPLEFT", 18, -32)
            status:SetWidth(308)
        end
        if type(status.SetJustifyH) == "function" then status:SetJustifyH("LEFT") end
        status:SetText("")
        local feedback = label(feedbackY, "GameFontNormalSmall", "")
        local footerTip = label(footerTipY, "GameFontDisableSmall", "Reload or log out to save. Remember sets auto-start.")
        local function button(parent, by, title, hint, action)
            local host = (parent == panel and content) or (parent and parent.aoContent) or parent
            local b = CreateFrame("Button", nil, host, "UIPanelButtonTemplate")
            b:SetSize(290, 22)
            b:SetPoint("TOP", host, "TOP", 0, by)
            b:SetText(title)
            if icons[title] then slot(b, icons[title]) end
            b:SetScript("OnEnter", function(self)
                if GameTooltip then
                    GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
                    GameTooltip:SetText(self:GetText() or title, 1, 0.82, 0)
                    GameTooltip:AddLine(hint, 1, 1, 1, true)
                    GameTooltip:Show()
                end
            end)
            b:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
            b:SetScript("OnClick", function()
                if InCombatLockdown() then notice("Available outside combat."); return end
                playSound("IG_MAINMENU_OPTION_CHECKBOX_ON")
                local ok, text = pcall(action)
                if not ok then text = "This action is unavailable." end
                if type(text) == "string" then feedback:SetText(text:gsub("[%c|]", " "):sub(1,180)) end
                updatePanel()
            end)
            return b
        end
        local refreshButton = button(panel, refreshY, "Inventory refresh",
            "Refresh bags, gear and bank visits. Keep the bank open until Pending clears. With Rewards enabled, keep shops open briefly to save prices. Excludes wallet. Click again to stop.", function()
                local start = not session
                toggle(start and "on" or "off")
                if start and not session then return "Refresh unavailable. Check your inventory and try again." end
                return session and "Refresh is on. Use Remember for auto-start." or "Refresh stopped. Last capture retained."
            end)
        local manual = button(panel, captureY, "Capture now", "Take one full snapshot without wallet and stop inventory refresh.", function()
            return manualExport("") and "Captured. Inventory refresh is off." or "Capture failed. Previous snapshot retained."
        end)
        local wallet = button(panel, captureY, "Include wallet", "Capture now with wallet information. Stops inventory refresh.", function()
            return manualExport("wallet") and "Capture finished. Check wallet availability in the companion." or "Capture failed."
        end)
        for i, b in ipairs({manual, wallet}) do
            b:SetSize(142, 22)
            b:ClearAllPoints()
            b:SetPoint("TOP", content, "TOP", i == 1 and -74 or 74, captureY)
        end
        local route = button(panel, turnInY, "Next turn-in", "Send the next ready quest to TomTom. No movement.",
            function()
                if AO.PauseRoute then AO.PauseRoute() end
                return AO.NextTurnIn()
            end)
        local paste = button(panel, pasteY, "TomTom Paste", "Open the TomTom window to review and paste your own route.", function()
            if not (TomTomPaste and TomTomPaste:IsShown()) then SlashCmdList.TOMTOM_PASTE("") end
            if TomTomPaste and TomTomPaste:IsShown() then
                if AO.PauseRoute then AO.PauseRoute() end
                panel:Hide()
            end
            return "Review the route in TomTom before you paste."
        end)
        local close = button(panel, footerBtnY, "Close", "Hide this menu.", function() end)
        close:SetScript("OnClick", function() panel:Hide() end)
        local launcher, launcherPip, launcherGlow
        local planRow
        if AO.GearPanel then planRow=AO.GearPanel(panel,button,label,feedback,{topY=gearTopY,descY=descY,host=content}) end
        -- Decorative headings for sections 2 and 3 sit after core labels 1..5.
        addSectionHeading(content, s2Top - 6, "Navigation & Guides")
        if hasGear then
            addSectionHeading(content, s3Top - 6, "Gear Review & Plans")
            addDivider(content, descY + 6, 304)
        end
        if not panel.aoHasNativeTitle then
            label(-8, "GameFontNormalLarge", "Azeroth Operator")
        end
        if AO.AchievementPanel then AO.AchievementPanel(panel,button,achY) end
        local meter = AO.MeterPanel and AO.MeterPanel(panel,button,json,hexByte,function() forget("Fights") end,meterY)
        if planRow then planRow(planRowY) end
        if AO.RoutePanel then AO.RoutePanel(panel,button,paste,502,function() return launcher end,pasteY) end
        local play
        if meter then
            play = button(panel, playY, "Start bags + fights",
                "Start inventory refresh without wallet and record your fights locally. The first valid fight replaces earlier sessions. Remember starts both next login. Stop both also clears auto-start.", function()
                    if session and meter.active() then
                        stopInventory(true)
                        meter.stop(true)
                        return "Both stopped. Reload or log out to save."
                    end
                    if AzerothOperatorMeterReady~=true then return "Enable Azeroth Operator Meter and restart the game." end
                    local recording = meter.active()
                    if not recording and not pcall(meter.start) then
                        return "Fight recorder unavailable. Inventory settings unchanged."
                    end
                    -- Start only the missing parts. Keep an existing recorder on capture failure.
                    if not session and not pcall(enable) then
                        stopInventory()
                        if not recording then meter.stop() end
                        return "Inventory unavailable. Previous settings retained."
                    end
                    return "Bags and fights on. Reload or log out to save."
                end)
        end
        if AO.GearPanel and AO.QuestHelp then
            local preview
            local help=button(panel,turnInY,"Quest help","Check the selected quest.",function()
                if AO.PauseRoute then AO.PauseRoute() end
                return AO.QuestHelp(true,preview)
            end)
            help:SetScript("OnLeave",function()
                preview=nil
                if GameTooltip then GameTooltip:Hide() end
            end)
            for i,b in ipairs({route,help}) do
                b:SetSize(142,22)
                b:ClearAllPoints()
                b:SetPoint("TOP",content,"TOP",i==1 and -74 or 74,turnInY)
            end
            help:SetScript("OnEnter",function(self)
                if not GameTooltip then return end
                local ok,title,text,point=pcall(AO.QuestHelp,false)
                preview=ok and point or nil
                GameTooltip:SetOwner(self,"ANCHOR_RIGHT")
                GameTooltip:SetText(ok and text and title or "Quest help", 1, 0.82, 0)
                GameTooltip:AddLine(ok and (text or title) or "Quest data unavailable. Check the log.",1,1,1,true)
                GameTooltip:Show()
            end)
        end
        local remember
        if meter then
            remember=button(panel,footerBtnY,"Remember",
                "Remember active features for this character. On login or reload, inventory refresh replaces the last export without wallet. The first new fight replaces earlier sessions. Click again to forget without stopping.",function()
                    if preference() then
                        AzerothOperatorAutoStart=nil
                        return "Auto-start off. Active features stay on this session."
                    end
                    if not session and not meter.active() then return "Start inventory refresh or record fights first." end
                    AzerothOperatorAutoStart=session and (meter.active() and "Both" or "Bags") or "Fights"
                    return "Auto-start saved for this character. Click Auto to forget."
                end)
            for i,b in ipairs({remember,close}) do
                b:SetSize(142,22)
                b:ClearAllPoints()
                b:SetPoint("TOP",content,"TOP",i==1 and -74 or 74,footerBtnY)
            end
            -- SavedVariables are available by world entry. Run only once per UI load.
            local pending
            local function resume()
                local mode=preference()
                if not pending or not mode or (pending~="Both" and pending~=mode) then return end
                if InCombatLockdown() then
                    panel:RegisterEvent("PLAYER_REGEN_ENABLED")
                    return
                end
                panel:UnregisterAllEvents()
                pending=nil
                if mode~="Bags" and not meter.active() and not pcall(meter.start) then
                    notice("Fight recorder unavailable. Check the Meter add-on.")
                end
                if mode~="Fights" and not session and not pcall(enable) then
                    stopInventory()
                    notice("Inventory unavailable. Check bags and start refresh again.")
                end
                updatePanel()
            end
            local function startup(_,event)
                panel:UnregisterAllEvents()
                if event=="PLAYER_ENTERING_WORLD" then
                    pending=preference()
                    updatePanel()
                    if not pending then return end
                end
                if C_Timer and type(C_Timer.After)=="function" then C_Timer.After(5,resume) end
            end
            panel:SetScript("OnEvent",startup)
            if entered then startup(panel,"PLAYER_ENTERING_WORLD")
            else panel:RegisterEvent("PLAYER_ENTERING_WORLD") end
        end
        local tint = {Off="ffaaaaaa", On="ff80ff60", Pending="ffffd100", Incomplete="ffff6060"}
        local pipColor = {On={0.32,0.92,0.34}, Pending={1.0,0.82,0.12}, Incomplete={0.96,0.30,0.28}}
        redraw = function()
            local state = not session and "Off" or session.dirty and "Pending" or session.failed and "Incomplete" or "On"
            local shops=shopVisits and ("  Shops: "..#shopVisits) or ""
            status:SetText("Refresh: |c" .. tint[state] .. state .. "|r  Banks: " .. capturedBanks .. shops .. "\nLast capture: " .. (lastCapture or "None this session"))
            refreshButton:SetText(session and "Stop inventory refresh" or "Start inventory refresh")
            if play then
                remember:SetText(preference() and "Auto: "..preference() or "Remember")
                play:SetText(session and meter.active() and "Stop bags + fights"
                    or session and "Add fight recorder" or meter.active() and "Add inventory refresh" or "Start bags + fights")
            end
            if launcherPip then
                local col = pipColor[state] or (meter and meter.active() and pipColor.On)
                if col then
                    if type(launcherPip.SetVertexColor) == "function" then
                        launcherPip:SetVertexColor(col[1], col[2], col[3], 1)
                    else
                        launcherPip:SetColorTexture(col[1], col[2], col[3], 1)
                    end
                    launcherPip:Show()
                else
                    launcherPip:Hide()
                end
            end
            if launcherGlow then
                if panel:IsShown() then launcherGlow:Show() else launcherGlow:Hide() end
            end
            route:SetEnabled(type(AO.NextTurnIn) == "function")
            paste:SetEnabled(SLASH_TOMTOM_PASTE1 == "/ttpaste" and type(SlashCmdList.TOMTOM_PASTE) == "function")
        end
        hookScript(panel, "OnShow", function() if launcherGlow then launcherGlow:Show() end end)
        hookScript(panel, "OnHide", function() if launcherGlow then launcherGlow:Hide() end end)
        updatePanel()
        -- Native Blizzard minimap-style circular medallion launcher (exact TrackingBorder geometry).
        launcher = CreateFrame("Button", "AzerothOperatorLauncher", UIParent)
        launcher:SetSize(32, 32)
        launcher:SetPoint("TOPRIGHT", UIParent, "TOPRIGHT", -38, -186)
        launcher:SetFrameStrata("MEDIUM")
        launcher:SetText("Azeroth")
        local lText = launcher:GetFontString()
        if lText and type(lText.Hide) == "function" then lText:Hide() end
        local lBg = launcher:CreateTexture(nil, "BACKGROUND")
        lBg:SetSize(25, 25)
        lBg:SetPoint("TOPLEFT", launcher, "TOPLEFT", 2, -4)
        lBg:SetTexture("Interface\\Minimap\\UI-Minimap-Background")
        local lIcon = launcher:CreateTexture(nil, "ARTWORK")
        lIcon:SetSize(20, 20)
        lIcon:SetPoint("TOPLEFT", launcher, "TOPLEFT", 6, -5)
        lIcon:SetTexture("Interface\\Icons\\INV_Misc_Orb_01")
        lIcon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
        if type(launcher.CreateMaskTexture) == "function" and type(lIcon.AddMaskTexture) == "function" then
            local lMask = launcher:CreateMaskTexture()
            lMask:SetAllPoints(lIcon)
            lMask:SetTexture("Interface\\CharacterFrame\\TempPortraitAlphaMask", "CLAMPTOBLACKADDITIVE", "CLAMPTOBLACKADDITIVE")
            lIcon:AddMaskTexture(lMask)
        end
        local lBorder = launcher:CreateTexture(nil, "OVERLAY", nil, 1)
        lBorder:SetSize(54, 54)
        lBorder:SetPoint("TOPLEFT", launcher, "TOPLEFT", 0, 0)
        lBorder:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")
        launcherGlow = launcher:CreateTexture(nil, "OVERLAY", nil, 2)
        launcherGlow:SetAllPoints()
        launcherGlow:SetTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")
        if type(launcherGlow.SetVertexColor) == "function" then launcherGlow:SetVertexColor(1, 0.85, 0.35, 0.65) end
        if type(launcherGlow.SetBlendMode) == "function" then launcherGlow:SetBlendMode("ADD") end
        launcherGlow:Hide()
        launcherPip = launcher:CreateTexture(nil, "OVERLAY", nil, 3)
        launcherPip:SetSize(9, 9)
        launcherPip:SetPoint("BOTTOMRIGHT", launcher, "BOTTOMRIGHT", -1, 1)
        if type(launcher.CreateMaskTexture) == "function" and type(launcherPip.AddMaskTexture) == "function" then
            launcherPip:SetColorTexture(1, 1, 1, 1)
            local pMask = launcher:CreateMaskTexture()
            pMask:SetAllPoints(launcherPip)
            pMask:SetTexture("Interface\\CharacterFrame\\TempPortraitAlphaMask", "CLAMPTOBLACKADDITIVE", "CLAMPTOBLACKADDITIVE")
            launcherPip:AddMaskTexture(pMask)
        else
            launcherPip:SetTexture("Interface\\CharacterFrame\\TempPortraitAlphaMask")
        end
        launcherPip:Hide()
        if type(launcher.SetHighlightTexture) == "function" then
            launcher:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight", "ADD")
        end
        local function resetIcon()
            lIcon:ClearAllPoints()
            lIcon:SetPoint("TOPLEFT", launcher, "TOPLEFT", 6, -5)
        end
        launcher:SetScript("OnMouseDown", function(_, mouseButton)
            if mouseButton and mouseButton ~= "LeftButton" then return end
            lIcon:ClearAllPoints()
            lIcon:SetPoint("TOPLEFT", launcher, "TOPLEFT", 7, -6)
        end)
        launcher:SetScript("OnMouseUp", resetIcon)
        launcher:SetScript("OnEnter", function(self)
            if not GameTooltip then return end
            GameTooltip:SetOwner(self, "ANCHOR_LEFT")
            GameTooltip:SetText("Azeroth Operator", 1, 0.82, 0)
            local state = not session and "Off" or session.dirty and "Pending" or session.failed and "Incomplete" or "On"
            local extraLine = meter and meter.active() and "   Fights: On" or ""
            GameTooltip:AddLine("Refresh: |c" .. tint[state] .. state .. "|r   Banks: " .. capturedBanks .. extraLine, 0.9, 0.88, 0.80, true)
            GameTooltip:AddLine("Click to open your companion. Drag to move.", 1, 1, 1, true)
            GameTooltip:Show()
        end)
        launcher:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
        launcher:SetScript("OnClick", function()
            if InCombatLockdown() then notice("Available outside combat."); return end
            if panel:IsShown() then panel:Hide() else panel:Show() end
            updatePanel()
        end)
        movable(launcher)
        hookScript(launcher, "OnDragStop", resetIcon)
        hookScript(launcher, "OnHide", resetIcon)
        updatePanel()
    end
    pcall(function()
        if not InCombatLockdown() then return createPanel() end
        -- A combat reload can deliver world entry before the menu is safe to build.
        local gate,entered=CreateFrame("Frame"),false
        gate:SetScript("OnEvent",function(_,event)
            if event=="PLAYER_ENTERING_WORLD" then entered=true end
            if InCombatLockdown() then return end
            gate:UnregisterAllEvents()
            pcall(createPanel,entered)
        end)
        gate:RegisterEvent("PLAYER_ENTERING_WORLD")
        gate:RegisterEvent("PLAYER_REGEN_ENABLED")
    end)
end

SLASH_AZEROTHOPERATOR1 = "/aoexport"
SlashCmdList.AZEROTHOPERATOR = manualExport
