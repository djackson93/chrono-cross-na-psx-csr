-- ram_dump.lua
-- Dumps MainRAM (2 MB) and DCache/scratchpad (1 KB) for _base, _turning and
-- _locked to .bin files, and writes a stack report listing every word on the
-- stack that looks like a return address into game code.

local STATE_DIR = "D:\\Chrono Cross Stuff\\Chrono Cross Handi Save States\\"
local PREFIX    = "9999-Radius Skip Testing_"
local OUT_DIR   = "D:\\Chrono Cross Stuff\\Lua\\dumps\\"   -- create this folder first
local STATES    = { "base", "turning", "locked" }

local STACK_FROM, STACK_TO = 0x1FE000, 0x200000   -- top 8 KB of RAM
local CODE_LO, CODE_HI = 0x80010000, 0x80100000    -- plausible code range

local function dump(domain, size, path)
  local f = assert(io.open(path, "wb"), "can't write " .. path .. " (does the folder exist?)")
  local CHUNK = 4096
  for base = 0, size - 1, CHUNK do
    local t = {}
    for i = 0, math.min(CHUNK, size - base) - 1 do
      t[#t + 1] = string.char(memory.read_u8(base + i, domain))
    end
    f:write(table.concat(t))
  end
  f:close()
end

console.clear()
local report = assert(io.open(OUT_DIR .. "stack_report.txt", "w"))

for _, name in ipairs(STATES) do
  local path = STATE_DIR .. PREFIX .. name .. ".State"
  console.log("Dumping " .. name .. "...")
  savestate.load(path)
  dump("MainRAM", 0x200000, OUT_DIR .. name .. "_main.bin")
  dump("DCache", 0x400, OUT_DIR .. name .. "_dcache.bin")

  report:write("== " .. name .. "\n")
  for a = STACK_FROM, STACK_TO - 4, 4 do
    local v = mainmemory.read_u32_le(a)
    if v >= CODE_LO and v < CODE_HI and v % 4 == 0 then
      report:write(string.format("  %08X: %08X\n", 0x80000000 + a, v))
    end
  end
end

report:close()
savestate.load(STATE_DIR .. PREFIX .. "locked.State")
console.log("Files in " .. OUT_DIR)
console.log("===== DONE =====")
