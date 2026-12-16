-- lockflag_transplant.lua
-- No filtering this time. Takes EVERY byte that differs between _base (free)
-- and _locked, writes the _base values into _locked each frame while holding
-- Up, and checks that Serge moves. Then it narrows that set down
-- automatically to the smallest group of bytes that still frees him.
--
-- Serge's own X/Y/Z (+0x3C..+0x47) are never copied, so he is not just
-- teleported back to where he stood in _base. v2 also copies his velocity
-- fields, the low 64 KB of main RAM and the 1 KB scratchpad.

local STATE_DIR  = "D:\\Chrono Cross Stuff\\Chrono Cross Handi Save States\\"
local FREE_STATE = STATE_DIR .. "9999-Radius Skip Testing_base.State"
local LOCK_STATE = STATE_DIR .. "9999-Radius Skip Testing_locked.State"
local OUT_FILE   = "D:\\Chrono Cross Stuff\\Lua\\lockflag_transplant_results.txt"

local BUTTON      = "P1 Up"
local TEST_FRAMES = 30
local SCAN_FROM, SCAN_TO = 0x000000, 0x1F0000   -- all main RAM except the stack
local SCRATCH = "auto"   -- find the scratchpad domain by name; nil to skip

local BASE_PTR, STRIDE, ACTOR_SLOT = 0x0E257C, 0x278, 1
local X_OFF, Z_OFF = 0x3C, 0x44
local SKIP_LO, SKIP_HI = 0x3C, 0x47             -- Serge X/Y/Z only (velocity is copied now)

local rd, wr = mainmemory.read_u8, mainmemory.write_u8
local tests = 0

local f = io.open(OUT_FILE, "w")
local function out(line) console.log(line); f:write(line .. "\n"); f:flush() end

local function serge()
  return mainmemory.read_u32_le(BASE_PTR) - 0x80000000 + ACTOR_SLOT * STRIDE
end
local function readxz()
  local a = serge()
  return mainmemory.read_s32_le(a + X_OFF), mainmemory.read_s32_le(a + Z_OFF)
end

-- Run _locked with a set of {off,val} writes applied every frame
local function frees(set)
  tests = tests + 1
  savestate.load(LOCK_STATE)
  local x0, z0 = readxz()
  for _ = 1, TEST_FRAMES do
    for i = 1, #set do
      local e = set[i]
      if e[3] then memory.write_u8(e[1], e[2], e[3]) else wr(e[1], e[2]) end
    end
    joypad.set({ [BUTTON] = true })
    emu.frameadvance()
  end
  local x1, z1 = readxz()
  return (math.abs(x1 - x0) + math.abs(z1 - z0)) > 0
end

local function concat(a, b)
  local r = {}
  for i = 1, #a do r[#r + 1] = a[i] end
  for i = 1, #b do r[#r + 1] = b[i] end
  return r
end

-- Smallest subset of `cands` that frees Serge when combined with `ctx`
local function minimize(cands, ctx, depth)
  if #cands <= 1 then return cands end
  local mid = math.floor(#cands / 2)
  local h1, h2 = {}, {}
  for i = 1, #cands do
    if i <= mid then h1[#h1 + 1] = cands[i] else h2[#h2 + 1] = cands[i] end
  end
  console.log(string.format("%s%d bytes (test %d)", string.rep(" ", depth), #cands, tests))
  if frees(concat(ctx, h1)) then return minimize(h1, ctx, depth + 1) end
  if frees(concat(ctx, h2)) then return minimize(h2, ctx, depth + 1) end
  -- Needs bytes from both halves
  local r1 = minimize(h1, concat(ctx, h2), depth + 1)
  local r2 = minimize(h2, concat(ctx, r1), depth + 1)
  return concat(r1, r2)
end

console.clear()

-- 1. Read free state
out("Reading _base RAM...")
savestate.load(FREE_STATE)
local free = {}
for a = SCAN_FROM, SCAN_TO - 1 do free[a] = rd(a) end

-- 1b. Bytes driven by input: _base + 3 frames idle vs _base + 3 frames
--     holding Up. Those (pad buffers, velocity, etc.) are never copied, or
--     the transplant would overwrite the Up press with "nothing held".
out("Finding input-driven bytes...")
local INPUT_FRAMES = 3
savestate.load(FREE_STATE)
for _ = 1, INPUT_FRAMES do emu.frameadvance() end
local idle = {}
for a = SCAN_FROM, SCAN_TO - 1 do idle[a] = rd(a) end
savestate.load(FREE_STATE)
for _ = 1, INPUT_FRAMES do joypad.set({ [BUTTON] = true }); emu.frameadvance() end
local inputByte = {}
local nInput = 0
for a = SCAN_FROM, SCAN_TO - 1 do
  if rd(a) ~= idle[a] then inputByte[a] = true; nInput = nInput + 1 end
end
idle = nil
out("Input-driven bytes excluded: " .. nInput)

-- 2. Diff against locked state
out("Reading _locked RAM...")
savestate.load(LOCK_STATE)
local s = serge()
local diff = {}
for a = SCAN_FROM, SCAN_TO - 1 do
  local skip = (a >= s + SKIP_LO and a <= s + SKIP_HI) or inputByte[a]
  if not skip and rd(a) ~= free[a] then diff[#diff + 1] = { a, free[a] } end
end
free = nil

-- List memory domains; use a scratchpad one only if it really exists
local domains = memory.getmemorydomainlist()
local dnames = {}
for _, d in pairs(domains) do dnames[#dnames + 1] = tostring(d) end
out("Memory domains: " .. table.concat(dnames, ", "))
if SCRATCH == "auto" then
  SCRATCH = nil
  for _, d in ipairs(dnames) do
    local l = d:lower()
    if l:find("scratch") or l:find("dcache") then SCRATCH = d end
  end
end

if SCRATCH then
  savestate.load(FREE_STATE)
  local sp = {}
  for a = 0, 0x3FF do sp[a] = memory.read_u8(a, SCRATCH) end
  savestate.load(LOCK_STATE)
  local n = 0
  for a = 0, 0x3FF do
    if memory.read_u8(a, SCRATCH) ~= sp[a] then diff[#diff + 1] = { a, sp[a], SCRATCH }; n = n + 1 end
  end
  out("Scratchpad (" .. SCRATCH .. ") bytes that differ: " .. n)
else
  out("No scratchpad domain in this BizHawk/core, skipped")
end
out(string.format("Serge at %08X; %d bytes differ", s + 0x80000000, #diff))

-- 3. Sanity checks
local none = frees({})
out("Locked, no writes:      " .. (none and "MOVES (bad: not locked?)" or "stuck (good)"))
local all = frees(diff)
out("Locked + all base bytes: " .. (all and "MOVES (good)" or "stuck"))

if none then
  out("STOP: _locked isn't locked when Up is held.")
elseif not all then
  out("STOP: even copying every differing byte doesn't free him.")
  out("      The lock likely lives in CPU/GPU/SPU state or is re-derived")
  out("      each frame before our writes land. Next step: Redux breakpoints.")
else
  out("Narrowing down...")
  local result = minimize(diff, {}, 0)
  out(string.format("Minimal set (%d byte%s, %d tests):", #result, #result == 1 and "" or "s", tests))
  table.sort(result, function(a, b) return a[1] < b[1] end)
  savestate.load(LOCK_STATE)   -- so "locked=" shows real locked values
  for _, r in ipairs(result) do
    local a = r[1]
    if r[3] then
      out(string.format("  1F80%04X (scratchpad/DCache)  locked=%02X  free=%02X", a, memory.read_u8(a, r[3]), r[2]))
    else
      local note = ""
      if a >= s and a < s + STRIDE then note = string.format("  (Serge +0x%03X)", a - s) end
      out(string.format("  %08X  locked=%02X  free=%02X%s", a + 0x80000000, rd(a), r[2], note))
    end
  end
end

f:close()
savestate.load(LOCK_STATE)
console.log("Results in " .. OUT_FILE)
console.log("===== DONE =====")
