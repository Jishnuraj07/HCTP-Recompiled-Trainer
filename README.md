# HCTP Recompiled Trainer

External memory trainer for **WWE SmackDown! Here Comes the Pain** (HCTP Recompiled - PC).

Works with the [HCTP Recompiled](https://github.com/BigDaddyJRich/hctp-recomp) Windows build (PS2Recomp).

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)

## Features

### Player 1
- **Infinite Health** (F1) — keeps every body part (head, body, arms, legs) at full HP
- **Infinite SmackDown!** (F2) — keeps every SmackDown! slot stored, so finishers are always available
- One-shot Heal / Fill SmackDown! buttons

### Opponent
- **One-Hit KO** (F4) — drops every body part to 1 HP
- **Drain SmackDown!** — empties the opponent's meter and stored finishers
- **Heal Opponent** — for fair play or testing
- **KO All / Drain All** — affects every CPU wrestler in multi-man matches (never the referee)
- **Keep Opp In Ring** (F9) / **Teleport Opp to Ring** — warps opponents back inside the ropes

### Match Rules & Season
- **No Count-Out** (F8)
- **Max Money** (F5) — sets ShopZone cash to $999,999

### Live match view
- A card per wrestler, updated 4 times a second: overall health, a bar per body part, stored SmackDown! slots and the meter
- The referee is never shown or affected

HCTP has no stamina system, so there is no stamina cheat.

## How It Works

HCTP Recompiled maps the PS2's 32 MB RDRAM into the Windows process as a large memory allocation. This trainer:

1. Finds the game process (`WWE SmackDown! Here Comes the Pain.exe`)
2. Locates the RDRAM base address by scanning the process's virtual memory for the 256 MB backing allocation
3. Reads/writes game values at known PS2 memory offsets (derived from the HCTP Recompiled source code and PCSX2 cheat research)

No game files are modified — everything is done through Windows `ReadProcessMemory` / `WriteProcessMemory`.

## Requirements

- Python 3.10 or later (uses `ctypes` and `tkinter`, both included with Python on Windows)
- Windows 10 or 11
- HCTP Recompiled (the game must be running)

## Usage

1. Launch the game (`WWE SmackDown! Here Comes the Pain.exe`)
2. Run the trainer:
   ```
   python trainer.py
   ```
3. The trainer attaches on launch if the game is already running; otherwise click **Attach**
4. Use the buttons, or the hotkeys while playing: they work even while the game window has focus
5. **On top** keeps the trainer above a windowed game

> **Note:** The trainer may need to be run as Administrator if it can't open the game process.

## Hotkeys

| Key | Action |
|-----|--------|
| F1 | Toggle Infinite Health (P1) |
| F2 | Toggle Infinite SmackDown! (P1) |
| F4 | One-Hit KO (Opponent) |
| F5 | Max Money (Season Mode) |
| F8 | No Count-Out |
| F9 | Toggle Keep Opponent In Ring |

## Known Addresses

All addresses are PS2 RDRAM offsets for SLUS-20787:

| Address | Description |
|---------|-------------|
| `0x526EA0` | `g_pChar[8]` — character object pointer array |
| `0x527B38` | `nChar` — number of active characters |
| `0x527B08` | Pause flag |
| `0x529300` | game2D object pointer |
| `0x45AF60` | Rule table base |

Per-wrestler fields, all verified against the recompiled game code:

| Where | Description |
|-------|-------------|
| `CChar+0xF0` | pointer to position vector (x, y, z) |
| `CChar+0x172` | place, written by `GetPlace`: 0 in ring, 1 ringside, 11 far outside (read-only) |
| `CChar+0x2AC` / `+0x2B0` / `+0x2B4` | SmackDown! stored / max stored / meter 0-99 (`AddSmackdown`) |
| `CCharHp+0x20` / `+0x28` | current / max HP, 4 × int16 (head, body, arms, legs) |

`CCharHp` is a separate object (vtable `0x47DE70`, owner `CChar*` at `+0x1C`) in the same 4 MB page as its `CChar`.

## Disclaimer

This trainer is for personal, single-player use with your own copy of the game. The game addresses are derived from the publicly available [HCTP Recompiled source code](https://github.com/BigDaddyJRich/hctp-recomp) (GPL-3.0).

## License

MIT
