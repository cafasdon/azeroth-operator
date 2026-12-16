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
        local panel = CreateFrame("Frame", nil, UIParent)
        panel:Hide()
        local extra = AO.GearPanel and 200 or 0
        local guideSpace = (AO.AchievementPanel and 38 or 0) + (AO.MeterPanel and 70 or 0)
        local width, height = 334, 336 + extra + guideSpace
        panel:SetSize(width, height)
        panel:SetPoint("CENTER")
        panel:SetFrameStrata("DIALOG")
        local background = panel:CreateTexture(nil, "BACKGROUND")
        background:SetAllPoints()
        background:SetColorTexture(0.105, 0.081, 0.067, 0.98)
        local leather = panel:CreateTexture(nil, "BACKGROUND", nil, 1)
        leather:SetAllPoints()
        leather:SetTexture("Interface\\DialogFrame\\UI-DialogBox-Background")
        leather:SetAlpha(0.68)
        -- Paint the frame behind native controls without adding mouse targets.
        local function plate(x, y, w, h, red, green, blue)
            local piece = panel:CreateTexture(nil, "BORDER")
            piece:SetPoint("TOPLEFT", panel, "TOPLEFT", x, -y)
            piece:SetSize(w, h)
            piece:SetColorTexture(red, green, blue, 1)
        end
        local function rim(inset, size, r, g, b)
            for _, x in ipairs({inset, width - inset - size}) do
                plate(x, inset, size, height - inset * 2, r, g, b)
            end
            for _, y in ipairs({inset, height - inset - size}) do
                plate(inset, y, width - inset * 2, size, r, g, b)
            end
        end
        rim(0, 2, 0.18, 0.12, 0.06)
        rim(2, 2, 0.83, 0.63, 0.32)
        rim(4, 3, 0.39, 0.26, 0.13)
        rim(8, 1, 0.64, 0.45, 0.24)
        plate(9, 9, width - 18, 26, 0.34, 0.06, 0.06)
        plate(9, 35, width - 18, 1, 0.87, 0.67, 0.35)
        -- Recess the status below the title. The text also identifies each state.
        plate(18, 37, width - 36, 38, 0.045, 0.035, 0.027)
        plate(19, 75, width - 38, 1, 0.46, 0.34, 0.18)
        for _, x in ipairs({16, width - 26}) do
            plate(x, 17, 10, 10, 0.88, 0.64, 0.26)
            plate(x + 2, 19, 6, 6, 0.16, 0.34, 0.52)
        end
        -- Draw the client's own action icons in their quickslot frames. Textures
        -- have no click handlers, so the whole row remains one native button.
        local function slot(parent, icon)
            local text = parent:GetFontString()
            text:ClearAllPoints()
            text:SetPoint("LEFT", parent, "LEFT", 26, 0)
            text:SetPoint("RIGHT", parent, "RIGHT", -5, 0)
            local art = parent:CreateTexture(nil, "ARTWORK")
            art:SetSize(17, 17)
            art:SetPoint("LEFT", parent, "LEFT", 7, 0)
            art:SetTexture("Interface\\Icons\\" .. icon)
            art:SetTexCoord(0.06, 0.94, 0.06, 0.94)
            local trim = parent:CreateTexture(nil, "OVERLAY")
            trim:SetSize(30, 30)
            trim:SetPoint("CENTER", art, "CENTER")
            trim:SetTexture("Interface\\Buttons\\UI-Quickslot2")
        end
        local icons = {
            ["Inventory refresh"]="INV_Misc_Bag_10", ["Capture now"]="INV_Misc_Book_09",
            ["Include wallet"]="INV_Misc_Coin_01", ["Next turn-in"]="INV_Misc_Map_01", ["Quest help"]="INV_Misc_Book_09",
            ["TomTom Paste"]="INV_Scroll_03", ["Scan bags"]="INV_Misc_Spyglass_03",
            ["Balanced"]="INV_Shield_06", ["Next option"]="INV_Helmet_03",
            ["Equip item"]="INV_Chest_Plate04", ["Match plan"]="INV_Misc_Note_01",
            ["Achievement guide"]="INV_Misc_Head_Dragon_01", ["Record fights"]="Ability_DualWield",
            ["Start bags + fights"]="INV_Misc_Bag_08", ["Remember"]="INV_Misc_PocketWatch_01",
            ["Azeroth"]="INV_Misc_Orb_01", ["Quest rewards"]="INV_Misc_Gift_01", ["Recipe help"]="Trade_Engineering",
            ["Route book"]="INV_Misc_Book_11", ["Point"]="INV_Misc_Map_01",
        }
        local function movable(widget)
            widget:SetMovable(true)
            widget:SetClampedToScreen(true)
            widget:EnableMouse(true)
            widget:RegisterForDrag("LeftButton")
            widget:SetScript("OnDragStart", function(self)
                if not InCombatLockdown() then self:StartMoving() end
            end)
            widget:SetScript("OnDragStop", function(self) self:StopMovingOrSizing() end)
        end
        movable(panel)
        local function label(y, font, text)
            local line = panel:CreateFontString(nil, "OVERLAY", font)
            line:SetPoint("TOP", 0, y)
            line:SetWidth(302)
            line:SetText(text)
            return line
        end
        label(-12, "GameFontNormalLarge", "|TInterface\\Icons\\INV_Misc_Orb_01:18|t  Azeroth Operator")
        local status = label(-40, "GameFontHighlight", "")
        local feedback = label(AO.GearPanel and -354 or -224, "GameFontHighlightSmall", "")
        label(-272 - extra - guideSpace, "GameFontNormalSmall", "Reload or log out to save. Remember sets auto-start.")
        local function button(parent, y, title, hint, action)
            local b = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
            b:SetSize(290, 28)
            b:SetPoint("TOP", 0, y)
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
                local ok, text = pcall(action)
                if not ok then text = "This action is unavailable." end
                if type(text) == "string" then feedback:SetText(text:gsub("[%c|]", " "):sub(1,180)) end
                updatePanel()
            end)
            return b
        end
        local refreshButton = button(panel, -82, "Inventory refresh",
            "Refresh bags, gear and bank visits. Keep the bank open until Pending clears. With Rewards enabled, keep shops open briefly to save prices. Excludes wallet. Click again to stop.", function()
                local start = not session
                toggle(start and "on" or "off")
                if start and not session then return "Refresh unavailable. Check your inventory and try again." end
                return session and "Refresh is on. Use Remember for auto-start." or "Refresh stopped. Last capture retained."
            end)
        local manual = button(panel, -116, "Capture now", "Take one full snapshot without wallet and stop inventory refresh.", function()
            return manualExport("") and "Captured. Inventory refresh is off." or "Capture failed. Previous snapshot retained."
        end)
        local wallet = button(panel, -116, "Include wallet", "Capture now with wallet information. Stops inventory refresh.", function()
            return manualExport("wallet") and "Capture finished. Check wallet availability in the companion." or "Capture failed."
        end)
        for i, b in ipairs({manual, wallet}) do
            b:SetSize(142, 28)
            b:ClearAllPoints()
            b:SetPoint("TOP", i == 1 and -74 or 74, -116)
        end
        local route = button(panel, -150, "Next turn-in", "Send the next ready quest to TomTom. No movement.",
            function()
                if AO.PauseRoute then AO.PauseRoute() end
                return AO.NextTurnIn()
            end)
        local paste = button(panel, -184, "TomTom Paste", "Open the TomTom window to review and paste your own route.", function()
            if not (TomTomPaste and TomTomPaste:IsShown()) then SlashCmdList.TOMTOM_PASTE("") end
            if TomTomPaste and TomTomPaste:IsShown() then
                if AO.PauseRoute then AO.PauseRoute() end
                panel:Hide()
            end
            return "Review the route in TomTom before you paste."
        end)
        local close = button(panel, -296 - extra - guideSpace, "Close", "Hide this menu.", function() end)
        close:SetScript("OnClick", function() panel:Hide() end)
        local launcher
        local planRow
        if AO.GearPanel then planRow=AO.GearPanel(panel,button,label,feedback) end
        if AO.AchievementPanel then AO.AchievementPanel(panel,button) end
        local meter = AO.MeterPanel and AO.MeterPanel(panel,button,json,hexByte,function() forget("Fights") end)
        if planRow then planRow(-394-guideSpace) end
        if AO.RoutePanel then AO.RoutePanel(panel,button,paste,height-88,function() return launcher end) end
        local play
        if meter then
            play = button(panel, -432, "Start bags + fights",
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
            local help=button(panel,-150,"Quest help","Check the selected quest.",function()
                if AO.PauseRoute then AO.PauseRoute() end
                return AO.QuestHelp(true,preview)
            end)
            help:SetScript("OnLeave",function()
                preview=nil
                if GameTooltip then GameTooltip:Hide() end
            end)
            for i,b in ipairs({route,help}) do
                b:SetSize(142,28)
                b:ClearAllPoints()
                b:SetPoint("TOP",panel,"TOP",i==1 and -74 or 74,-150)
            end
            help:SetScript("OnEnter",function(self)
                if not GameTooltip then return end
                local ok,title,text,point=pcall(AO.QuestHelp,false)
                preview=ok and point or nil
                GameTooltip:SetOwner(self,"ANCHOR_RIGHT")
                GameTooltip:SetText(ok and text and title or "Quest help")
                GameTooltip:AddLine(ok and (text or title) or "Quest data unavailable. Check the log.",1,1,1,true)
                GameTooltip:Show()
            end)
        end
        local remember
        if meter then
            remember=button(panel,-296-extra-guideSpace,"Remember",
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
                b:SetSize(142,28)
                b:ClearAllPoints()
                b:SetPoint("TOP",panel,"TOP",i==1 and -74 or 74,-296-extra-guideSpace)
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
        redraw = function()
            local state = not session and "Off" or session.dirty and "Pending" or session.failed and "Incomplete" or "On"
            local shops=shopVisits and ("   Shops: "..#shopVisits) or ""
            status:SetText("Refresh: |c" .. tint[state] .. state .. "|r   Banks: " .. capturedBanks .. shops .. "\nLast capture: " .. (lastCapture or "None this session"))
            refreshButton:SetText(session and "Stop inventory refresh" or "Start inventory refresh")
            if play then
                remember:SetText(preference() and "Auto: "..preference() or "Remember")
                play:SetText(session and meter.active() and "Stop bags + fights"
                    or session and "Add fight recorder" or meter.active() and "Add inventory refresh" or "Start bags + fights")
            end
            route:SetEnabled(type(AO.NextTurnIn) == "function")
            paste:SetEnabled(SLASH_TOMTOM_PASTE1 == "/ttpaste" and type(SlashCmdList.TOMTOM_PASTE) == "function")
        end
        updatePanel()
        launcher = button(UIParent, -175, "Azeroth", "Click to open your companion. Drag to move.", function()
            if panel:IsShown() then panel:Hide() else panel:Show() end
        end)
        launcher:SetSize(112, 27)
        launcher:ClearAllPoints()
        launcher:SetPoint("TOPRIGHT", UIParent, "TOPRIGHT", -38, -186)
        movable(launcher)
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
