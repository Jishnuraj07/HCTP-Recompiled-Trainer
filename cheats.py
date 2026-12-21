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
OFF_CHAR_FLAG166 = 0x172       # flag byte (reversal vulnerability)
OFF_CHAR_FLAG167 = 0x173       # target flag byte
OFF_CHAR_FIGHT_BITS = 0x18A    # CMot::Fight bit 3
OFF_CHAR_PAD_ON = 0x1DA        # newly pressed buttons (u16)
OFF_CHAR_FINISHER = 0x240      # finisher id (Chk_SmackDown)
OFF_CHAR_USED = 0x244          # once-per-finisher counter
OFF_CHAR_SLOT = 0x390          # match slot index

# Body damage offsets within CChar (HCTP body-part damage system)
# These are float values: 0.0 = no damage, higher = more damaged
OFF_DMG_HEAD = 0x9F4
OFF_DMG_BODY = 0x9F8
OFF_DMG_LARM = 0x9FC
OFF_DMG_RARM = 0xA00
OFF_DMG_LLEG = 0xA04
OFF_DMG_RLEG = 0xA08

# Spirit / momentum meter
OFF_SPIRIT = 0xA10             # Spirit gauge (float, 0.0 to ~300.0+)
OFF_SPIRIT_STATE = 0xA18       # Spirit state (0=normal, 1=special, 2=danger)

# Stamina
OFF_STAMINA = 0xA20            # Stamina (float)

# Health (overall)
OFF_HEALTH = 0xA0C             # Overall health/damage accumulator (float)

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
        if ptr is None:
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
    if not opp_idxs:
        opp_idxs = [i for i in range(min(n, 8)) if i != p1_idx]
    return p1_idx, opp_idxs


# --- Cheat Functions ---

def freeze_health(handle, rdram_base: int, slot: int) -> bool:
    """Set all body damage to 0 (fully healed) for the given character slot."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return False
    ok = True
    for off in [OFF_DMG_HEAD, OFF_DMG_BODY, OFF_DMG_LARM, OFF_DMG_RARM, OFF_DMG_LLEG, OFF_DMG_RLEG, OFF_HEALTH]:
        ok = ok and write_float(handle, rdram_base + ptr + off, 0.0)
    return ok


def max_spirit(handle, rdram_base: int, slot: int) -> bool:
    """Max out spirit/momentum meter for the given character slot."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return False
    ok = write_float(handle, rdram_base + ptr + OFF_SPIRIT, 300.0)
    ok = ok and write_u32(handle, rdram_base + ptr + OFF_SPIRIT_STATE, 1)
    return ok


def drain_spirit(handle, rdram_base: int, slot: int) -> bool:
    """Drain spirit/momentum meter to 0 (danger zone) for the given slot."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return False
    ok = write_float(handle, rdram_base + ptr + OFF_SPIRIT, 0.0)
    ok = ok and write_u32(handle, rdram_base + ptr + OFF_SPIRIT_STATE, 2)
    return ok


def max_damage_opponent(handle, rdram_base: int, slot: int) -> bool:
    """Max out all body damage for the given slot (one-hit KO setup)."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return False
    ok = True
    for off in [OFF_DMG_HEAD, OFF_DMG_BODY, OFF_DMG_LARM, OFF_DMG_RARM, OFF_DMG_LLEG, OFF_DMG_RLEG]:
        ok = ok and write_float(handle, rdram_base + ptr + off, 500.0)
    ok = ok and write_float(handle, rdram_base + ptr + OFF_HEALTH, 500.0)
    return ok


def restore_stamina(handle, rdram_base: int, slot: int) -> bool:
    """Restore stamina to full."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return False
    return write_float(handle, rdram_base + ptr + OFF_STAMINA, 100.0)


def set_money(handle, rdram_base: int, amount: int = 999999) -> bool:
    """Set season mode money to the given amount."""
    ok = write_u32(handle, rdram_base + ADDR_SEASON_MONEY, amount)
    if not ok:
        ok = write_u32(handle, rdram_base + ADDR_P1_MONEY_ALT, amount)
    return ok


def fill_smackdown_meter(handle, rdram_base: int, slot: int) -> bool:
    """Fill the SmackDown/Special meter and enable finisher for the given slot."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return False
    ok = write_float(handle, rdram_base + ptr + OFF_SPIRIT, 300.0)
    ok = ok and write_u32(handle, rdram_base + ptr + OFF_SPIRIT_STATE, 1)
    ok = ok and write_u32(handle, rdram_base + ptr + OFF_CHAR_USED, 0)
    return ok


def drain_smackdown_meter(handle, rdram_base: int, slot: int) -> bool:
    """Drain the SmackDown/Special meter to danger zone for the given slot."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return False
    ok = write_float(handle, rdram_base + ptr + OFF_SPIRIT, 0.0)
    ok = ok and write_u32(handle, rdram_base + ptr + OFF_SPIRIT_STATE, 2)
    return ok


def easy_reversal(handle, rdram_base: int, slot: int) -> bool:
    """Make reversals easier for the given slot by setting fight/vulnerability flags."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return False
    ok = write_u8(handle, rdram_base + ptr + OFF_CHAR_FLAG166, 0)
    ok = ok and write_u8(handle, rdram_base + ptr + OFF_CHAR_FIGHT_BITS,
                         read_u8(handle, rdram_base + ptr + OFF_CHAR_FIGHT_BITS) or 0)
    return ok


def weaken_opponent_reversal(handle, rdram_base: int, slot: int) -> bool:
    """Make opponent unable to reverse by setting their vulnerability flags high."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return False
    ok = write_u8(handle, rdram_base + ptr + OFF_CHAR_FLAG166, 1)
    ok = ok and write_u8(handle, rdram_base + ptr + OFF_CHAR_FLAG167, 1)
    return ok


def infinite_finisher(handle, rdram_base: int, slot: int) -> bool:
    """Keep finisher available (reset used counter, keep spirit in Special state)."""
    ptr = get_char_ptr(handle, rdram_base, slot)
    if ptr is None:
        return False
    ok = write_u32(handle, rdram_base + ptr + OFF_CHAR_USED, 0)
    ok = ok and write_float(handle, rdram_base + ptr + OFF_SPIRIT, 300.0)
    ok = ok and write_u32(handle, rdram_base + ptr + OFF_SPIRIT_STATE, 1)
    return ok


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


def teleport_opp_to_p1(handle, rdram_base: int, p1_slot: int, opp_slot: int) -> bool:
    """Teleport opponent near P1's position."""
    p1_pos = get_char_position(handle, rdram_base, p1_slot)
    if p1_pos is None:
        return teleport_to_ring(handle, rdram_base, opp_slot)
    return set_char_position(handle, rdram_base, opp_slot, p1_pos[0] + 1.0, p1_pos[1])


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
        # Read damage values
        for name, off in [("head", OFF_DMG_HEAD), ("body", OFF_DMG_BODY),
                          ("larm", OFF_DMG_LARM), ("rarm", OFF_DMG_RARM),
                          ("lleg", OFF_DMG_LLEG), ("rleg", OFF_DMG_RLEG),
                          ("health", OFF_HEALTH)]:
            char_info[name] = read_float(handle, rdram_base + ptr + off)
        char_info["spirit"] = read_float(handle, rdram_base + ptr + OFF_SPIRIT)
        char_info["spirit_state"] = read_u32(handle, rdram_base + ptr + OFF_SPIRIT_STATE)
        char_info["stamina"] = read_float(handle, rdram_base + ptr + OFF_STAMINA)
        chars.append(char_info)
    info["chars"] = chars
    return info
