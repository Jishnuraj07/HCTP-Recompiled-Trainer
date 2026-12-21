"""
HCTP Recompiled Trainer - Cheat Engine
WWE SmackDown! Here Comes the Pain (SLUS-20787)

All addresses are PS2 RDRAM offsets from the game's known memory map,
derived from the HCTP Recompiled source code and known PCSX2 cheat research.
"""
import struct
from memory import (
    read_u32, write_u32, read_u16, write_u16,
    read_u8, write_u8, read_float, write_float, read_bytes, write_bytes,
)

# --- Game addresses (PS2 RDRAM offsets) ---
ADDR_G_PCHAR = 0x526EA0        # g_pChar[8] - array of 8 character object pointers
ADDR_NCHAR = 0x527B38          # GameVariables::nChar - number of active characters
ADDR_PAUSE = 0x527B08          # Pause flag
ADDR_GAME2D_PTR = 0x529300     # game2D object pointer
ADDR_FRAME_SKIP = 0x52A328     # Frame skip flag
ADDR_REPLAY = 0x527BF0         # GameVariables::replay
ADDR_RULE_TABLE = 0x45AF60     # Rule table base

# Match rule address (GetRule() base)
ADDR_RULE_BASE = 0x4920C0      # GetRule() 0x1f53f0
ADDR_RULE_COUNTOUT = 0x4920D2  # GetRule()+0x12: count-out enable byte

# CChar struct offsets (HCTP-specific, from source analysis)
OFF_CHAR_ID = 0x30             # cast/roster code (u16)
OFF_CHAR_TARGET = 0x3C         # target CChar pointer
OFF_CHAR_MOTION = 0xA4         # current motion id
OFF_CHAR_POS_PTR = 0xF0        # position vector pointer
# Written every frame by GetPlace 0x1e0dc0: 0 = in ring, 1 = ringside floor, 11 = far outside.
# Never write it: a wrong value makes the game treat the wrestler as outside the ring.
OFF_CHAR_PLACE = 0x172
OFF_CHAR_FIGHT_BITS = 0x18A    # CMot::Fight bit 3
OFF_CHAR_PAD_ON = 0x1DA        # newly pressed buttons (u16)
OFF_CHAR_FINISHER = 0x240      # finisher id (Chk_SmackDown)
OFF_CHAR_USED = 0x244          # once-per-finisher counter
OFF_CHAR_SLOT = 0x390          # match slot index

REFEREE_IDS = (0x13EC, 0x13F6)  # IsHebner 0x1b9a10
RING_HALF_SIZE = 32.0           # GetPlace: in ring while |x| <= 32 and |z| <= 32

# SmackDown meter, int32 fields on CChar (AddSmackdown 0x1e5470, Chk_SmackDown 0x1e2c80)
OFF_SD_STOCK = 0x2AC           # stored SmackDowns; a finisher needs > 0
OFF_SD_MAX = 0x2B0             # max stock
OFF_SD_PART = 0x2B4            # partial meter 0..99, rolls into stock at 100

# Health is a separate CCharHp object (ctor 0x1f3990, size 0x50) found by its vtable.
# 4 body parts (head, body, arms, legs) as int16: current at +0x20, max at +0x28.
# Higher = healthier; CCharHp::Level100 = sum(cur) * 100 / sum(max).
VT_CCHARHP = 0x47DE70
OFF_HP_VTABLE = 0x18
OFF_HP_OWNER = 0x1C
OFF_HP_CUR = 0x20
OFF_HP_MAX = 0x28
HP_PARTS = ("head", "body", "arms", "legs")
CHAR_PAGE_SIZE = 0x400000      # each CChar and its CCharHp share one 4 MB page

# Season mode money address
ADDR_SEASON_MONEY = 0x5D4E04   # Season mode shopzone cash (u32)

# Alternative well-known cheat addresses from PCSX2 community
ADDR_P1_MONEY_ALT = 0x68A964   # Alternative money address


def get_char_ptr(handle, rdram_base: int, slot: int) -> int | None:
    if slot < 0 or slot > 7:
        return None
    ptr = read_u32(handle, rdram_base + ADDR_G_PCHAR + slot * 4)
    if ptr is None or ptr == 0:
        return None
    return ptr & 0x0FFFFFFF  # mask to RAM range


def get_num_chars(handle, rdram_base: int) -> int:
    n = read_u32(handle, rdram_base + ADDR_NCHAR)
    return n if n is not None and n <= 8 else 0


def get_char_roster_id(handle, rdram_base: int, char_ptr: int) -> int | None:
    return read_u16(handle, rdram_base + char_ptr + OFF_CHAR_ID)


def find_player_slots(handle, rdram_base: int) -> tuple[int | None, list[int]]:
    """Find the g_pChar index for P1 and all opponent indices.

    Returns (p1_index, [opponent_indices]) by reading each character's
    match slot field (OFF_CHAR_SLOT = 0x390). Slot 0 = P1 position.
    Characters with slot > 0 that aren't the referee are opponents.
    """
    n = get_num_chars(handle, rdram_base)
    p1_idx = None
    opp_idxs = []
    for i in range(min(n, 8)):
        ptr = get_char_ptr(handle, rdram_base, i)
        if ptr is None or is_referee(handle, rdram_base, ptr):
            continue
        slot = read_u32(handle, rdram_base + ptr + OFF_CHAR_SLOT)
        if slot is None:
            continue
        if slot == 0:
            p1_idx = i
        elif slot <= 7:
            opp_idxs.append(i)
    if p1_idx is None:
        p1_idx = 0
    return p1_idx, opp_idxs


def is_referee(handle, rdram_base: int, char_ptr: int) -> bool:
    return get_char_roster_id(handle, rdram_base, char_ptr) in REFEREE_IDS


# --- Cheat Functions ---

_hp_cache: dict[int, int] = {}


def _hp_valid(handle, rdram_base: int, hp: int, char_ptr: int) -> bool:
    raw = read_bytes(handle, rdram_base + hp + OFF_HP_VTABLE, 8)
    if not raw:
        return False
    vt, owner = struct.unpack("<II", raw)
    return vt == VT_CCHARHP and owner & 0x0FFFFFFF == char_ptr


def find_char_hp(handle, rdram_base: int, slot: int) -> int | None:
    """RDRAM offset of this character's CCharHp, scanning its 4 MB page once."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return None
    hp = _hp_cache.get(ptr)
    if hp is not None and _hp_valid(handle, rdram_base, hp, ptr):
        return hp
    page = ptr & ~(CHAR_PAGE_SIZE - 1)
    buf = read_bytes(handle, rdram_base + page, CHAR_PAGE_SIZE)
    if not buf:
        return None
    needle = struct.pack("<II", VT_CCHARHP, ptr)
    i = buf.find(needle)
    while i != -1 and i % 4:
        i = buf.find(needle, i + 1)
    if i == -1:
        return None
    _hp_cache[ptr] = page + i - OFF_HP_VTABLE
    return _hp_cache[ptr]


def read_hp(handle, rdram_base: int, slot: int) -> tuple[tuple[int, ...], tuple[int, ...]] | None:
    """(current, max) HP per body part, or None."""
    hp = find_char_hp(handle, rdram_base, slot)
    if hp is None:
        return None
    raw = read_bytes(handle, rdram_base + hp + OFF_HP_CUR, 16)
    if not raw:
        return None
    vals = struct.unpack("<8h", raw)
    return vals[:4], vals[4:]


def _write_hp(handle, rdram_base: int, slot: int, values) -> bool:
    hp = find_char_hp(handle, rdram_base, slot)
    if hp is None:
        return False
    return write_bytes(handle, rdram_base + hp + OFF_HP_CUR, struct.pack("<4h", *values))


def heal(handle, rdram_base: int, slot: int) -> bool:
    """Restore every body part to max HP."""
    hp = read_hp(handle, rdram_base, slot)
    if hp is None:
        return False
    return _write_hp(handle, rdram_base, slot, hp[1])


def one_hit_ko(handle, rdram_base: int, slot: int) -> bool:
    """Drop every body part to 1 HP, so the next hit or pin finishes them."""
    return _write_hp(handle, rdram_base, slot, (1, 1, 1, 1))


def set_money(handle, rdram_base: int, amount: int = 999999) -> bool:
    """Set season mode money to the given amount."""
    ok = write_u32(handle, rdram_base + ADDR_SEASON_MONEY, amount)
    if not ok:
        ok = write_u32(handle, rdram_base + ADDR_P1_MONEY_ALT, amount)
    return ok


def read_smackdown(handle, rdram_base: int, slot: int) -> tuple[int, int, int] | None:
    """(stock, max_stock, partial) for the SmackDown meter, or None."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return None
    raw = read_bytes(handle, rdram_base + ptr + OFF_SD_STOCK, 12)
    if not raw:
        return None
    return struct.unpack("<3i", raw)


def fill_smackdown_meter(handle, rdram_base: int, slot: int) -> bool:
    """Fill every SmackDown slot, so finishers are available."""
    sd = read_smackdown(handle, rdram_base, slot)
    if sd is None:
        return False
    ptr = get_char_ptr(handle, rdram_base, slot)
    full = sd[1] if 0 < sd[1] <= 9 else 5
    return write_u32(handle, rdram_base + ptr + OFF_SD_STOCK, full)


def drain_smackdown_meter(handle, rdram_base: int, slot: int) -> bool:
    """Empty the SmackDown meter (no stock, no partial fill)."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return False
    return write_bytes(handle, rdram_base + ptr + OFF_SD_STOCK, struct.pack("<i", 0)) and \
        write_bytes(handle, rdram_base + ptr + OFF_SD_PART, struct.pack("<i", 0))


def no_count_out(handle, rdram_base: int) -> bool:
    """Disable count-out in the current match."""
    return write_u8(handle, rdram_base + ADDR_RULE_COUNTOUT, 0)


def get_char_position(handle, rdram_base: int, slot: int) -> tuple[float, float] | None:
    """Read character X,Z position. CChar+0xF0 is a pointer to pos vec (x +0, z +8)."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return None
    pos_ptr = read_u32(handle, rdram_base + ptr + OFF_CHAR_POS_PTR)
    if pos_ptr is None or pos_ptr == 0:
        return None
    pos_ptr &= 0x0FFFFFFF
    x = read_float(handle, rdram_base + pos_ptr)
    z = read_float(handle, rdram_base + pos_ptr + 8)
    if x is None or z is None:
        return None
    return (x, z)


def set_char_position(handle, rdram_base: int, slot: int, x: float, z: float) -> bool:
    """Set character X,Z position. CChar+0xF0 is a pointer to pos vec (x +0, z +8)."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return False
    pos_ptr = read_u32(handle, rdram_base + ptr + OFF_CHAR_POS_PTR)
    if pos_ptr is None or pos_ptr == 0:
        return False
    pos_ptr &= 0x0FFFFFFF
    ok = write_float(handle, rdram_base + pos_ptr, x)
    ok = ok and write_float(handle, rdram_base + pos_ptr + 8, z)
    return ok


def teleport_to_ring(handle, rdram_base: int, slot: int) -> bool:
    """Teleport character to ring center (0.0, 0.0)."""
    return set_char_position(handle, rdram_base, slot, 0.0, 0.0)


def is_outside_ring(handle, rdram_base: int, slot: int) -> bool:
    pos = get_char_position(handle, rdram_base, slot)
    if pos is None:
        return False
    return abs(pos[0]) > RING_HALF_SIZE or abs(pos[1]) > RING_HALF_SIZE


def read_match_info(handle, rdram_base: int) -> dict:
    """Read current match information."""
    info = {}
    info["num_chars"] = get_num_chars(handle, rdram_base)
    info["paused"] = read_u32(handle, rdram_base + ADDR_PAUSE)

    chars = []
    for i in range(min(info["num_chars"], 8)):
        ptr = get_char_ptr(handle, rdram_base, i)
        if ptr is None:
            chars.append(None)
            continue
        match_slot = read_u32(handle, rdram_base + ptr + OFF_CHAR_SLOT)
        char_info = {
            "index": i,
            "match_slot": match_slot,
            "ptr": ptr,
            "roster_id": get_char_roster_id(handle, rdram_base, ptr),
        }
        char_info["referee"] = is_referee(handle, rdram_base, ptr)
        if not char_info["referee"]:
            char_info["hp"] = read_hp(handle, rdram_base, i)
            char_info["smackdown"] = read_smackdown(handle, rdram_base, i)
        chars.append(char_info)
    info["chars"] = chars
    return info
