-- cc_bridge.lua  (v1)  -  lets Claude look at and drive BizHawk through files
--
-- Run it in the Lua Console NEXT TO cc_csr.lua (both scripts open, both running).
-- Everything happens in  D:\Chrono Cross Stuff\Lua\bridge\
--
--   status.txt    rewritten every second: frame, map, scenario, control word,
--                 music volume, every actor's script position and X/Z
--   cmd.txt       Claude writes commands here. First line "id <n>"; a new id is
--                 run once, top to bottom. You never need to touch it.
--   results.txt   what each command did (appended; frame numbers included)
--   *.png         screenshots, *.State savestates made by commands
--
-- It only reads cmd.txt and only writes inside the bridge folder (screenshots,
-- savestates, text). It never touches your numbered quick-save slots except to
-- LOAD one when a command says "load".
--
-- Commands (one per line):
--   load N                 load quick-save slot N (0-9)
--   loadfile NAME          load bridge\NAME (a .State made by savefile)
--   savefile NAME          save a state to bridge\NAME
--   hold BTN[+BTN..] F     hold buttons for F frames   (Up Down Left Right Cross
--                          Circle Square Triangle Start Select L1 R1 L2 R2)
--   tap BTN                press 3 frames, release 8
--   mash BTN F             tap BTN repeatedly for F frames
--   wait F                 do nothing for F frames
--   until_map M F          wait until MAP_ID == M (max F frames)
--   until_pc E PC F        wait until actor E's script position == PC (hex)
--   until_free F           wait until the player has control
--   mash_until_free BTN F  tap BTN until the player has control (text, choices)
--   until_log TEXT F       wait until csr_text_log.txt gets a line containing TEXT
--   shot NAME              screenshot to bridge\NAME.png
--   peek ADDR LEN          hex bytes from RAM (ADDR hex, 80xxxxxx or 0xxxxx)
--   poke ADDR HEX          write bytes to RAM
--   status                 write a status snapshot into results.txt
--   reload_csr             make cc_csr.lua re-read cc_csr_table.lua
--   speed N                emulation speed percent (client.speedmode)
--   note TEXT              just writes TEXT to results.txt
-- A command that times out writes TIMEOUT and the rest of the list is skipped.

local DIR      = "D:\\Chrono Cross Stuff\\Lua\\bridge\\"
local LUA_DIR  = "D:\\Chrono Cross Stuff\\Lua\\"
local CMD      = DIR .. "cmd.txt"
local RESULTS  = DIR .. "results.txt"
local STATUS   = DIR .. "status.txt"
local VISITS   = DIR .. "visits.txt"     -- every map entered, in order (for locking tested rooms)
local CSR_LOG  = LUA_DIR .. "csr_text_log.txt"

local MAP_ID, SCENARIO, CTL = 0x0E57A6, 0x0E57A0, 0x0E411C
local ACTOR_BASE, ACTOR_COUNT, STRIDE, PC_OFF = 0x0E257C, 0x0E2578, 0x278, 0x228
local MUSIC_VOL = 0x08AC45      -- found by comparing savestates (127 = full)

local band = bit.band
local function u8(a) return mainmemory.read_u8(a) end
local function u16(a) return mainmemory.read_u16_le(a) end
local function u32(a) return mainmemory.read_u32_le(a) end
local function s32(a) local v = u32(a); if v >= 0x80000000 then v = v - 0x100000000 end; return v end

local function out(line)
  local f = io.open(RESULTS, "a")
  if f then f:write(string.format("f%-8d %s\n", emu.framecount(), line)); f:close() end
  console.log("[bridge] " .. line)
end

local function playerHasControl()
  -- control word bit 2 = movement locked by a script
  return band(u32(CTL), 0x4) == 0
end

local function actors()
  local base, n = u32(ACTOR_BASE), u32(ACTOR_COUNT)
  local t = {}
  if base < 0x80000000 or base >= 0x80200000 or n == 0 or n > 64 then return t end
  base = base - 0x80000000
  for e = 0, n - 1 do
    local a = base + e * STRIDE
    t[#t + 1] = string.format("%d:pc=%04X x=%d z=%d", e, u16(a + PC_OFF),
      math.floor(s32(a + 0x3C) / 65536), math.floor(s32(a + 0x44) / 65536))
  end
  return t
end

local function statusText()
  return string.format("frame %d  map %d  scen %d  ctl %08X  control %s  music %d\n%s\n",
    emu.framecount(), u16(MAP_ID), u16(SCENARIO), u32(CTL),
    playerHasControl() and "yes" or "no", u8(MUSIC_VOL), table.concat(actors(), "  "))
end

local function writeStatus()
  local f = io.open(STATUS, "w")
  if f then f:write(statusText()); f:close() end
end

local function addr(s)
  local v = tonumber(s, 16)
  if v >= 0x80000000 then v = v - 0x80000000 end
  return v
end

local BTN = { up="Up", down="Down", left="Left", right="Right", cross="Cross", x="Cross",
  circle="Circle", o="Circle", square="Square", triangle="Triangle", start="Start",
  select="Select", l1="L1", r1="R1", l2="L2", r2="R2" }
local function buttons(spec)
  local t = {}
  for b in string.gmatch(spec, "[^+]+") do
    local name = BTN[string.lower(b)]
    if name then t["P1 " .. name] = true end
  end
  return t
end

local function logSize()
  local f = io.open(CSR_LOG, "r"); if not f then return 0 end
  local n = f:seek("end"); f:close(); return n
end
local function logHasSince(pos, text)
  local f = io.open(CSR_LOG, "r"); if not f then return false end
  f:seek("set", pos); local s = f:read("*a") or ""; f:close()
  return string.find(s, text, 1, true) ~= nil
end

-- running state
local lastId = nil
local queue = {}          -- remaining command lines of the current list
local curId = nil
local job = nil           -- current timed command

local function startCommand(line)
  local w = {}
  for x in string.gmatch(line, "%S+") do w[#w + 1] = x end
  local c = string.lower(w[1] or "")
  if c == "" or c == "id" then return end
  if c == "load" then savestate.loadslot(tonumber(w[2])); out("load slot " .. w[2])
  elseif c == "loadfile" then savestate.load(DIR .. w[2]); out("loadfile " .. w[2])
  elseif c == "savefile" then savestate.save(DIR .. w[2]); out("savefile " .. w[2])
  elseif c == "hold" then job = { kind = "hold", pad = buttons(w[2]), left = tonumber(w[3]) }
  elseif c == "tap" then job = { kind = "tap", pad = buttons(w[2]), left = 11, t = 0 }
  elseif c == "mash" then job = { kind = "tap", pad = buttons(w[2]), left = tonumber(w[3]), t = 0 }
  elseif c == "wait" then job = { kind = "wait", left = tonumber(w[2]) }
  elseif c == "until_map" then job = { kind = "until", left = tonumber(w[3]), what = line,
      test = function() return u16(MAP_ID) == tonumber(w[2]) end }
  elseif c == "until_pc" then
    local e, pc = tonumber(w[2]), tonumber(w[3], 16)
    job = { kind = "until", left = tonumber(w[4]), what = line, test = function()
      local base = u32(ACTOR_BASE)
      if base < 0x80000000 then return false end
      return u16(base - 0x80000000 + e * STRIDE + PC_OFF) == pc end }
  elseif c == "until_free" then job = { kind = "until", left = tonumber(w[2]), what = line, test = playerHasControl }
  elseif c == "mash_until_free" then job = { kind = "until", left = tonumber(w[3]), what = line,
      pad = buttons(w[2]), t = 0, test = playerHasControl }
  elseif c == "until_log" then
    local pos = logSize()
    job = { kind = "until", left = tonumber(w[3]), what = line, test = function() return logHasSince(pos, w[2]) end }
  elseif c == "shot" then client.screenshot(DIR .. w[2] .. ".png"); out("shot " .. w[2] .. ".png")
  elseif c == "peek" then
    local a, n, h = addr(w[2]), tonumber(w[3]), {}
    for i = 0, n - 1 do h[#h + 1] = string.format("%02X", u8(a + i)) end
    out("peek " .. w[2] .. " " .. table.concat(h))
  elseif c == "poke" then
    local a, hx = addr(w[2]), w[3]
    for i = 0, #hx / 2 - 1 do mainmemory.write_u8(a + i, tonumber(hx:sub(i * 2 + 1, i * 2 + 2), 16)) end
    out("poke " .. w[2] .. " " .. hx)
  elseif c == "status" then out("status " .. statusText())
  elseif c == "reload_csr" then
    local f = io.open(DIR .. "reload_table.flag", "w"); if f then f:write("1"); f:close() end
    out("reload_csr requested")
  elseif c == "speed" then client.speedmode(tonumber(w[2])); out("speed " .. w[2])
  elseif c == "note" then out("note " .. string.sub(line, 6))
  else out("unknown command: " .. line) end
end

local function readCommands()
  local f = io.open(CMD, "r"); if not f then return end
  local s = f:read("*a") or ""; f:close()
  local id = string.match(s, "^%s*id%s+(%S+)")
  if not id or id == lastId then return end
  lastId = id; curId = id; queue = {}; job = nil
  for line in string.gmatch(s, "[^\r\n]+") do queue[#queue + 1] = line end
  out("==== run id " .. id .. " (" .. (#queue - 1) .. " commands)")
end

-- step the current timed job by one frame; returns true when it is finished
local function stepJob()
  if job.kind == "hold" then
    joypad.set(job.pad); job.left = job.left - 1
    return job.left <= 0
  elseif job.kind == "tap" then
    job.t = job.t + 1
    if job.t % 11 < 3 then joypad.set(job.pad) end
    job.left = job.left - 1
    return job.left <= 0
  elseif job.kind == "wait" then
    job.left = job.left - 1
    return job.left <= 0
  elseif job.kind == "until" then
    if job.test() then out("ok    " .. job.what); return true end
    if job.pad then
      job.t = job.t + 1
      if job.t % 11 < 3 then joypad.set(job.pad) end
    end
    job.left = job.left - 1
    if job.left <= 0 then
      out("TIMEOUT " .. job.what .. "  -> rest of id " .. tostring(curId) .. " skipped")
      out("status " .. statusText())
      queue = {}
      return true
    end
    return false
  end
  return true
end

console.log("cc_bridge v2 running (logs visited maps to bridge\\visits.txt). Folder: " .. DIR)
out("---- bridge started")
local idle = true
local lastMap = nil
local function logVisit()
  local m = u16(MAP_ID)
  if m ~= lastMap then
    lastMap = m
    local f = io.open(VISITS, "a")
    if f then
      f:write(string.format("%s  frame %d  map %d  scen %d\n", os.date("%Y-%m-%d %H:%M:%S"),
        emu.framecount(), m, u16(SCENARIO)))
      f:close()
    end
  end
end
while true do
  if job then
    if stepJob() then job = nil end
  elseif #queue > 0 then
    local line = table.remove(queue, 1)
    startCommand(line)
  else
    if emu.framecount() % 15 == 0 then readCommands() end
  end
  if job == nil and #queue == 0 and curId then out("==== done id " .. tostring(curId)); curId = nil end
  if emu.framecount() % 60 == 0 then writeStatus() end
  if emu.framecount() % 10 == 0 then logVisit() end
  emu.frameadvance()
end
