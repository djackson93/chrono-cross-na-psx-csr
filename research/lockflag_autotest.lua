-- lockflag_autotest.lua
-- Tests every address in lockflag_shortlist_ranked.txt (most likely first): loads the LOCKED state,
-- writes the FREE value every frame while holding a direction, and checks
-- whether Serge's position changed. Prints the addresses that let him move.
--
-- Serge's position comes from the actor array (leads from Dakota's Redux notes,
-- unverified): pointer to the array at 800E257C, 0x278 bytes per actor,
-- X at +0x3C and Z at +0x44 (32-bit). The script prints the values at start:
-- if X/Z look like nonsense or don't change when you walk, change ACTOR_SLOT
-- or the offsets.

local STATE_DIR = "D:\\Chrono Cross Stuff\\Chrono Cross Handi Save States\\"
local LOCK_STATE = STATE_DIR .. "9999-Radius Skip Testing_locked.State"
local LUA_DIR   = "D:\\Chrono Cross Stuff\\Lua\\"
local IN_FILE   = LUA_DIR .. "lockflag_shortlist_ranked.txt"
local OUT_FILE  = LUA_DIR .. "lockflag_autotest_results.txt"
local FREE_STATE = STATE_DIR .. "9999-Radius Skip Testing_base.State"
local RUN_SINGLES = "auto"  -- "auto" = only if the ALL group frees Serge; true/false to force

local BASE_PTR   = 0x0E257C
local ACTOR_SLOT = 1        -- Serge is slot 1 in this room (found by probe)
local STRIDE     = 0x278
local X_OFF, Z_OFF = 0x3C, 0x44

local BUTTON = "P1 Up"   -- direction to hold; check names in BizHawk's
                         -- Virtual Pad if this doesn't press anything
local TEST_FRAMES = 30

local function actor()
  return mainmemory.read_u32_le(BASE_PTR) - 0x80000000 + ACTOR_SLOT * STRIDE
end

local function readxz()
  local a = actor()
  return mainmemory.read_s32_le(a + X_OFF), mainmemory.read_s32_le(a + Z_OFF)
end

local function run(pokes, state)
  savestate.load(state or LOCK_STATE)
  local a0, b0 = readxz()
  for _ = 1, TEST_FRAMES do
    for _, p in ipairs(pokes) do mainmemory.write_u8(p.off, p.free) end
    joypad.set({ [BUTTON] = true })
    emu.frameadvance()
  end
  local a1, b1 = readxz()
  return math.abs(a1 - a0) + math.abs(b1 - b0)
end

-- Load shortlist
local cands = {}
for raw in io.lines(IN_FILE) do
  local line = raw:gsub("\r", "")
  local a, fv = line:match("^(%x%x%x%x%x%x%x%x)%s+(%x%x)")
  if a then
    cands[#cands + 1] = { off = tonumber(a, 16) - 0x80000000, free = tonumber(fv, 16) }
  end
end

console.clear()
local f = io.open(OUT_FILE, "w")
local function out(line) console.log(line); f:write(line .. "\n") end

savestate.load(LOCK_STATE)
local x, z = readxz()
out(string.format("Actor base %08X  X=%d  Z=%d", actor() + 0x80000000, x, z))

-- Controls: the test is only meaningful if FREE moves and LOCKED doesn't
local control = run({}, FREE_STATE)
out("Control, _base + hold " .. BUTTON .. ": " .. control .. "  (must be > 0)")
local baseline = run({})
out("Baseline, _locked + hold " .. BUTTON .. ": " .. baseline .. "  (should be 0)")
if control == 0 then
  out("STOP: no movement even when free. Position read or button name is wrong;")
  out("      try ACTOR_SLOT 1..3, or check BUTTON in the Virtual Pad.")
  f:close()
  console.log("===== DONE (stopped early) =====")
  return
end

-- Group tests: poke a whole block at once
local function inrange(c, lo, hi)
  local a = c.off + 0x80000000
  return a >= lo and a < hi
end
local groups = {
  { "ALL candidates",            function(c) return true end },
  { "8006D draw lists",          function(c) return inrange(c, 0x8006CF00, 0x8006E800) end },
  { "800E 20-byte table",        function(c) return inrange(c, 0x800E2600, 0x800E3A00) end },
  { "80175-80177 data",          function(c) return inrange(c, 0x80175000, 0x80178000) end },
  { "80143-80144 / 8015FD",      function(c) return inrange(c, 0x80143D00, 0x80144200) or inrange(c, 0x8015FD00, 0x8015FE00) end },
  { "everything else",           function(c)
      return not (inrange(c, 0x8006CF00, 0x8006E800) or inrange(c, 0x800E2600, 0x800E3A00)
        or inrange(c, 0x80175000, 0x80178000) or inrange(c, 0x80143D00, 0x80144200)
        or inrange(c, 0x8015FD00, 0x8015FE00)) end },
}
local allHit = false
for _, g in ipairs(groups) do
  local set = {}
  for _, c in ipairs(cands) do if g[2](c) then set[#set + 1] = c end end
  local moved = run(set)
  out(string.format("GROUP %-24s %4d bytes -> moved %d%s", g[1], #set, moved,
    moved > baseline and "   <== HIT" or ""))
  if g[1] == "ALL candidates" and moved > baseline then allHit = true end
end

if RUN_SINGLES == true or (RUN_SINGLES == "auto" and allHit) then
  out("Single-byte pass...")
  for i, c in ipairs(cands) do
    if (i - 1) % 25 == 0 then
      console.log(string.format("testing %d / %d  (%08X)", i, #cands, 0x80000000 + c.off))
    end
    local moved = run({ c })
    if moved > baseline then
      out(string.format("MOVED  %08X <- %02X   (delta %d)", 0x80000000 + c.off, c.free, moved))
    end
  end
end

f:close()
console.log("Results in " .. OUT_FILE)
console.log("===== DONE =====")
savestate.load(LOCK_STATE)
