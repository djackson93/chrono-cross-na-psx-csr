-- lockflag_diff.lua
-- BizHawk (1.12.1+), PSX core. Finds the RAM byte(s) that lock Serge in place
-- when the woman's dialogue starts.
--
-- Uses 3 named savestates (see STATE_DIR below):
--   _base    = FREE : standing near her, before talking (no input held)
--   _turning = TURN : she is mid turn-around, Serge can still move
--   _locked  = LOCK : dialogue has started, Serge is locked
--
-- Logic: keep bytes that are stable within each state, identical in FREE and
-- TURN, and different in LOCK. Since the event script is already running in
-- TURN, "script is running" flags drop out and what's left is the lock itself
-- (plus text-box state).

-- Set this to the folder holding the .State files (keep the trailing \\)
local STATE_DIR = "D:\\Chrono Cross Stuff\\Chrono Cross Handi Save States\\"
local SLOT_FREE = STATE_DIR .. "9999-Radius Skip Testing_base.State"
local SLOT_TURN = STATE_DIR .. "9999-Radius Skip Testing_turning.State"
local SLOT_LOCK = STATE_DIR .. "9999-Radius Skip Testing_locked.State"
local loadstate = savestate.load
local START, STOP = 0x000000, 0x1FFFFF   -- full 2 MB of MainRAM
local STABLE_FRAMES = 1                   -- keep small: TURN window is short
local OUT = "D:\\Chrono Cross Stuff\\Lua\\lockflag_candidates.txt"

local rd = mainmemory.read_u8

local function advance(n)
  for _ = 1, n do emu.frameadvance() end
end

local function popcount(x)
  local c = 0
  while x > 0 do c = c + (x % 2); x = math.floor(x / 2) end
  return c
end

console.clear()

-- Pass 1: FREE state, drop anything that changes frame to frame
console.log("Pass 1: FREE")
loadstate(SLOT_FREE)
local base = {}
for a = START, STOP do base[a - START + 1] = rd(a) end
advance(STABLE_FRAMES)
local cand = {}
for a = START, STOP do
  if rd(a) == base[a - START + 1] then cand[#cand + 1] = a end
end
console.log("  stable: " .. #cand)

-- Pass 2: TURN state must match FREE
console.log("Pass 2: TURN")
loadstate(SLOT_TURN)
local keep = {}
for _, a in ipairs(cand) do
  if rd(a) == base[a - START + 1] then keep[#keep + 1] = a end
end
advance(STABLE_FRAMES)
cand = {}
for _, a in ipairs(keep) do
  if rd(a) == base[a - START + 1] then cand[#cand + 1] = a end
end
console.log("  match FREE: " .. #cand)

-- Pass 3: LOCK state must differ from FREE, and be stable
console.log("Pass 3: LOCK")
loadstate(SLOT_LOCK)
local lockv = {}
keep = {}
for _, a in ipairs(cand) do
  local v = rd(a)
  if v ~= base[a - START + 1] then keep[#keep + 1] = a; lockv[a] = v end
end
advance(STABLE_FRAMES)
local results = {}
for _, a in ipairs(keep) do
  local v = rd(a)
  if v == lockv[a] then
    local free = base[a - START + 1]
    results[#results + 1] = {
      addr = a, free = free, lock = v,
      bits = popcount(bit.bxor(free, v)),
    }
  end
end

-- Single-bit flips and 0<->nonzero changes first: most flag-like
table.sort(results, function(x, y)
  if x.bits ~= y.bits then return x.bits < y.bits end
  return x.addr < y.addr
end)

local f = io.open(OUT, "w")
f:write("PSX addr    free  lock  xor   bits\n")
for i, r in ipairs(results) do
  local line = string.format("%08X    %02X    %02X    %02X    %d",
    0x80000000 + r.addr, r.free, r.lock, bit.bxor(r.free, r.lock), r.bits)
  f:write(line .. "\n")
  if i <= 40 then console.log(line) end
end
f:close()
console.log(#results .. " candidates written to " .. OUT)

loadstate(SLOT_LOCK)
console.log("===== DONE =====")
