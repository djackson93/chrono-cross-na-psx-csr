-- lockflag_filter.lua
-- Second pass: narrows lockflag_candidates.txt using extra savestates.
--
-- A real lock flag should:
--   * have the FREE value in every state where Serge can move
--   * have the LOCK value in every state where he can't, no matter which
--     text box is on screen or who is talking
-- Text and graphics bytes change from box to box, so extra LOCK states
-- remove most of them.
--
-- Make any of these that you can (missing files are skipped):
--   _base2     free, standing somewhere else in the room, facing another way
--   _turning2  her turn-around again, at a different frame of the turn
--   _locked2   a few text boxes later in her dialogue
--   _locked3   during the old man's dialogue, before the fight starts
--   _locked4   any other locked moment (box mid-scroll, choice, etc.)

local STATE_DIR = "D:\\Chrono Cross Stuff\\Chrono Cross Handi Save States\\"
local PREFIX    = "9999-Radius Skip Testing_"
local LUA_DIR   = "D:\\Chrono Cross Stuff\\Lua\\"
local IN_FILE   = LUA_DIR .. "lockflag_candidates.txt"
local OUT_FILE  = LUA_DIR .. "lockflag_shortlist.txt"

local FREE_STATES = { "base", "turning", "base2", "turning2" }
local LOCK_STATES = { "locked", "locked2", "locked3", "locked4" }
local STABLE_FRAMES = 1

-- Skip the PSX stack (very top of RAM): it always churns
local SKIP_FROM = 0x1F0000

local rd = mainmemory.read_u8

local function exists(p)
  local h = io.open(p, "rb")
  if h then h:close() return true end
  return false
end

-- Load candidates
local cands = {}
for raw in io.lines(IN_FILE) do
  local line = raw:gsub("\r", "")
  local a, fv, lv = line:match("^(%x%x%x%x%x%x%x%x)%s+(%x%x)%s+(%x%x)")
  if a then
    local off = tonumber(a, 16) - 0x80000000
    if off < SKIP_FROM then
      cands[#cands + 1] = { off = off, free = tonumber(fv, 16), lock = tonumber(lv, 16) }
    end
  end
end
console.clear()
console.log("Loaded " .. #cands .. " candidates")

local function filter(stateName, field)
  local path = STATE_DIR .. PREFIX .. stateName .. ".State"
  if not exists(path) then
    console.log("  (skip, missing) " .. stateName)
    return
  end
  savestate.load(path)
  local keep = {}
  for _, c in ipairs(cands) do
    if rd(c.off) == c[field] then keep[#keep + 1] = c end
  end
  for _ = 1, STABLE_FRAMES do emu.frameadvance() end
  cands = {}
  for _, c in ipairs(keep) do
    if rd(c.off) == c[field] then cands[#cands + 1] = c end
  end
  console.log(string.format("  %-9s -> %d left", stateName, #cands))
end

for _, s in ipairs(FREE_STATES) do filter(s, "free") end
for _, s in ipairs(LOCK_STATES) do filter(s, "lock") end

local f = io.open(OUT_FILE, "w")
f:write("PSX addr    free  lock\n")
for i, c in ipairs(cands) do
  local line = string.format("%08X    %02X    %02X", 0x80000000 + c.off, c.free, c.lock)
  f:write(line .. "\n")
  if i <= 60 then console.log(line) end
end
f:close()
console.log(#cands .. " written to " .. OUT_FILE)
console.log("===== DONE =====")
