-- radius_window.lua
-- Measures the movement window: how many frames Serge can still move before
-- the lock bit (800E411C & 0x2) gets set.
--
--   From _turning: frames left in the window from that point.
--   From _pretalk (optional): a state saved a few frames BEFORE pressing
--   Cross on her. The script presses Cross on frame 1 and counts frames until
--   the lock, which is the full window length.

local STATE_DIR = "D:\\Chrono Cross Stuff\\Chrono Cross Handi Save States\\"
local PREFIX    = "9999-Radius Skip Testing_"
local FLAGS     = 0x0E411C
local TALK_BUTTON = "P1 Cross"
local MAX_FRAMES  = 600

local function exists(p)
  local h = io.open(p, "rb"); if h then h:close() return true end; return false
end

local function locked() return mainmemory.read_u32_le(FLAGS) % 4 >= 2 end

local function measure(name, pressTalk)
  local path = STATE_DIR .. PREFIX .. name .. ".State"
  if not exists(path) then console.log(name .. ": no state, skipped"); return end
  savestate.load(path)
  if locked() then console.log(name .. ": already locked at frame 0"); return end
  for f = 1, MAX_FRAMES do
    if pressTalk and f == 1 then joypad.set({ [TALK_BUTTON] = true }) end
    emu.frameadvance()
    if locked() then
      console.log(string.format("%s: lock bit set after %d frame(s)%s", name, f,
        pressTalk and " (Cross pressed on frame 1)" or ""))
      return
    end
  end
  console.log(name .. ": lock never set within " .. MAX_FRAMES .. " frames")
end

console.clear()
measure("turning", false)
measure("pretalk", true)
savestate.load(STATE_DIR .. PREFIX .. "turning.State")
console.log("===== DONE =====")
