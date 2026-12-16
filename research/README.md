# Research scripts

BizHawk Lua scripts used while working out how the game locks movement during
dialogue. Not needed to build the patch; kept because they show the method.

| Script | What it did |
|---|---|
| `lockflag_diff.lua`, `lockflag_filter.lua` | RAM diffs between free / turning / locked savestates |
| `lockflag_probe.lua` | finds button names and which actor slot is Serge |
| `lockflag_autotest.lua`, `lockflag_transplant.lua` | tried to free Serge by restoring RAM; showed the lock is re-applied every frame by code |
| `ram_dump.lua` | dumps RAM + stack report, which led to disassembling the interpreter |
| `radius_unlock.lua` | NOPs the branch at 0x800C5530 so Serge can walk during dialogue |
| `radius_window.lua` | counts frames until the dialogue lock is set |

Paths at the top of each script point at the original author's folders; change them.
