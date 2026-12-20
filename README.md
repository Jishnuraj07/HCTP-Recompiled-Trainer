# HCTP Recompiled Trainer

External memory trainer for **WWE SmackDown! Here Comes the Pain** (HCTP Recompiled - PC).

Works with the [HCTP Recompiled](https://github.com/BigDaddyJRich/hctp-recomp) Windows build (PS2Recomp).

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)

## Features

### Player 1
- **Infinite Health** (F1) — continuously heals all body-part damage
- **Max Spirit / Momentum** (F2) — keeps spirit gauge full (Special state)
- **Infinite Stamina** (F3) — stamina never drops
- One-shot Heal / Fill Spirit / Fill Stamina buttons

### Opponent
- **One-Hit KO Setup** (F4) — maxes out all damage on opponent
- **Drain Spirit** — drops opponent's momentum to Danger zone
- **Heal Opponent** (F6) — for fair play or testing
- **KO All / Drain All** — affects every CPU character in multi-man matches

### Season Mode
- **Max Money** (F5) — sets ShopZone cash to $999,999

### Match Info
- Live display of all characters' health, spirit, stamina, and body-part damage
- Character slot and roster ID readout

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
3. Click **Attach to Game**
4. Use the buttons or hotkeys during a match

> **Note:** The trainer may need to be run as Administrator if it can't open the game process.

## Hotkeys

| Key | Action |
|-----|--------|
| F1 | Toggle Infinite Health (P1) |
| F2 | Toggle Max Spirit (P1) |
| F3 | Toggle Infinite Stamina (P1) |
| F4 | One-Hit KO Setup (Opponent) |
| F5 | Max Money (Season Mode) |
| F6 | Heal Opponent |

## Known Addresses

All addresses are PS2 RDRAM offsets for SLUS-20787:

| Address | Description |
|---------|-------------|
| `0x526EA0` | `g_pChar[8]` — character object pointer array |
| `0x527B38` | `nChar` — number of active characters |
| `0x527B08` | Pause flag |
| `0x529300` | game2D object pointer |
| `0x45AF60` | Rule table base |

CChar struct offsets for body damage, spirit, and stamina are documented in `cheats.py`.

## Disclaimer

This trainer is for personal, single-player use with your own copy of the game. The game addresses are derived from the publicly available [HCTP Recompiled source code](https://github.com/BigDaddyJRich/hctp-recomp) (GPL-3.0).

## License

MIT
