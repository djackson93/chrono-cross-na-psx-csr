-- radius_unlock.lua
-- Lets Serge move while dialogue has him locked, so you can walk to the
-- stairs during the Radius scene and see what happens.
--
-- How the lock works (from the RAM dumps):
--   800C540C  = player control routine (Serge = actor in scratchpad 1F800004)
--   800C552C  andi $v0, $a0, 6      ; $a0 = word at 800E411C
--   800C5530  bnez $v0, 800C5A5C    ; bit 0x2 set -> skip all movement
--   800E411C  = 0x4000 in _base/_turning, 0x4002 in _locked (bit 0x2 = lock)
-- This script replaces the bnez with a NOP every frame. Stop the script to
-- put the original instruction back.
--
-- Run it, then play normally (load any state, walk, talk, etc.).

local PATCH_ADDR = 0x0C5530          -- MainRAM offset of 800C5530
local ORIGINAL   = 0x1440014A        -- bnez $v0, 0x800C5A5C
local NOP        = 0x00000000
local FLAGS      = 0x0E411C          -- 800E411C
local BASE_PTR, COUNT_PTR = 0x0E257C, 0x0E2578
local STRIDE, X_OFF, Z_OFF = 0x278, 0x3C, 0x44
local SERGE_SLOT = 1                 -- slot 1 in the Radius room

local rd32 = mainmemory.read_u32_le

-- Make sure the code is what we expect before touching it
local cur = rd32(PATCH_ADDR)
if cur ~= ORIGINAL and cur ~= NOP then
  console.log(string.format("800C5530 holds %08X, not the expected %08X.", cur, ORIGINAL))
  console.log("Code isn't loaded here (different overlay?). Load a field state and rerun.")
  console.log("===== DONE (nothing patched) =====")
  return
end

local function restore()
  if rd32(PATCH_ADDR) == NOP then mainmemory.write_u32_le(PATCH_ADDR, ORIGINAL) end
  console.log("Original instruction restored.")
  console.log("===== DONE =====")
end
event.onexit(restore)

console.clear()
console.log("Lock bypass active. Stop the script to restore.")

local lastFlags, lastBase, lastCount = nil, nil, nil
local frame = 0

while true do
  -- Re-apply every frame (overlays can reload, and the CPU caches code)
  if rd32(PATCH_ADDR) == ORIGINAL then mainmemory.write_u32_le(PATCH_ADDR, NOP) end

  local flags = rd32(FLAGS)
  local base  = rd32(BASE_PTR)
  local count = rd32(COUNT_PTR)
  local s = base - 0x80000000 + SERGE_SLOT * STRIDE
  local x, z = 0, 0
  if s > 0 and s < 0x1FFFF0 then
    x = mainmemory.read_s32_le(s + X_OFF)
    z = mainmemory.read_s32_le(s + Z_OFF)
  end

  gui.text(2, 2,  string.format("800E411C %08X  lock bit: %s", flags,
    (flags % 4 >= 2) and "SET (bypassed)" or "clear"))
  gui.text(2, 16, string.format("Serge X %d  Z %d", x, z))

  if lastFlags and flags ~= lastFlags then
    console.log(string.format("f%d  800E411C %08X -> %08X", frame, lastFlags, flags))
  end
  if lastBase and (base ~= lastBase or count ~= lastCount) then
    console.log(string.format("f%d  ACTOR TABLE CHANGED (base %08X->%08X, count %d->%d): room change?",
      frame, lastBase, base, lastCount, count))
  end
  lastFlags, lastBase, lastCount = flags, base, count

  frame = frame + 1
  emu.frameadvance()
end
