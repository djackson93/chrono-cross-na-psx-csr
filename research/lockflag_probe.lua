-- lockflag_probe.lua
-- Works out which button names this BizHawk/PSX core uses and which actor
-- slot is Serge. Loads _base, holds each direction for 30 frames, and
-- reports every actor whose X/Z changed.

local STATE_DIR = "D:\\Chrono Cross Stuff\\Chrono Cross Handi Save States\\"
local FREE_STATE = STATE_DIR .. "9999-Radius Skip Testing_base.State"

local BASE_PTR  = 0x0E257C
local COUNT_PTR = 0x0E2578
local STRIDE    = 0x278
local X_OFF, Z_OFF = 0x3C, 0x44
local FRAMES = 30

console.clear()
savestate.load(FREE_STATE)

-- 1. Real button names
local names = {}
for k, _ in pairs(joypad.get()) do names[#names + 1] = k end
table.sort(names)
console.log("Buttons: " .. table.concat(names, ", "))

-- Pick direction names that actually exist
local dirs = {}
for _, n in ipairs(names) do
  local l = n:lower()
  if l:find("up") or l:find("down") or l:find("left") or l:find("right") then
    if not l:find("analog") and not l:find("stick") then dirs[#dirs + 1] = n end
  end
end
console.log("Direction buttons found: " .. table.concat(dirs, ", "))

-- 2. Actor table
local base = mainmemory.read_u32_le(BASE_PTR) - 0x80000000
local count = mainmemory.read_u32_le(COUNT_PTR)
if count < 1 or count > 64 then count = 16 end
console.log(string.format("Actor base %08X, count %d", base + 0x80000000, count))

local function snap()
  local t = {}
  for s = 0, count - 1 do
    local a = base + s * STRIDE
    t[s] = { mainmemory.read_s32_le(a + X_OFF), mainmemory.read_s32_le(a + Z_OFF) }
  end
  return t
end

-- 3. Hold each direction and see who moves
local anyMove = false
for _, d in ipairs(dirs) do
  savestate.load(FREE_STATE)
  local before = snap()
  for _ = 1, FRAMES do
    joypad.set({ [d] = true })
    emu.frameadvance()
  end
  local after = snap()
  for s = 0, count - 1 do
    local dx = after[s][1] - before[s][1]
    local dz = after[s][2] - before[s][2]
    if dx ~= 0 or dz ~= 0 then
      anyMove = true
      console.log(string.format("  %-12s slot %2d (%08X)  dX=%d  dZ=%d",
        d, s, base + s * STRIDE + 0x80000000, dx, dz))
    end
  end
end

if not anyMove then
  console.log("Nothing moved for any direction. Either input isn't reaching the")
  console.log("game (check controller type: try Dual Shock vs digital pad), or")
  console.log("X/Z aren't at +0x3C/+0x44 in this build.")
end
savestate.load(FREE_STATE)
console.log("===== DONE =====")
