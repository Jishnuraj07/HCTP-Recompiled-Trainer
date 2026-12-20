import ctypes
import ctypes.wintypes as wt
from ctypes import byref, sizeof, create_string_buffer

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

PROCESS_ALL_ACCESS = 0x1F0FFF
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_VM_OPERATION = 0x0008
PROCESS_QUERY_INFORMATION = 0x0400
TH32CS_SNAPPROCESS = 0x00000002
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
PAGE_READWRITE = 0x04
PAGE_EXECUTE_READWRITE = 0x40

class PROCESSENTRY32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("cntUsage", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
        ("th32ModuleID", wt.DWORD),
        ("cntThreads", wt.DWORD),
        ("th32ParentProcessID", wt.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wt.DWORD),
        ("szExeFile", ctypes.c_char * 260),
    ]

class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wt.DWORD),
        ("RegionSize", ctypes.c_size_t),
        ("State", wt.DWORD),
        ("Protect", wt.DWORD),
        ("Type", wt.DWORD),
    ]


def find_process(name_part: str) -> int | None:
    snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snap == -1:
        return None
    entry = PROCESSENTRY32()
    entry.dwSize = sizeof(entry)
    if not kernel32.Process32First(snap, byref(entry)):
        kernel32.CloseHandle(snap)
        return None
    while True:
        try:
            exe = entry.szExeFile.decode("utf-8", errors="replace")
        except Exception:
            exe = ""
        if name_part.lower() in exe.lower():
            pid = entry.th32ProcessID
            kernel32.CloseHandle(snap)
            return pid
        if not kernel32.Process32Next(snap, byref(entry)):
            break
    kernel32.CloseHandle(snap)
    return None


def open_process(pid: int):
    access = PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_VM_OPERATION | PROCESS_QUERY_INFORMATION
    handle = kernel32.OpenProcess(access, False, pid)
    if not handle:
        return None
    return handle


def close_process(handle):
    kernel32.CloseHandle(handle)


def read_bytes(handle, address: int, size: int) -> bytes | None:
    buf = create_string_buffer(size)
    n = ctypes.c_size_t(0)
    ok = kernel32.ReadProcessMemory(handle, ctypes.c_void_p(address), buf, size, byref(n))
    if not ok or n.value != size:
        return None
    return buf.raw


def write_bytes(handle, address: int, data: bytes) -> bool:
    n = ctypes.c_size_t(0)
    ok = kernel32.WriteProcessMemory(handle, ctypes.c_void_p(address), data, len(data), byref(n))
    return bool(ok and n.value == len(data))


def read_u32(handle, address: int) -> int | None:
    raw = read_bytes(handle, address, 4)
    if raw is None:
        return None
    return int.from_bytes(raw, "little")


def write_u32(handle, address: int, value: int) -> bool:
    return write_bytes(handle, address, (value & 0xFFFFFFFF).to_bytes(4, "little"))


def read_u16(handle, address: int) -> int | None:
    raw = read_bytes(handle, address, 2)
    if raw is None:
        return None
    return int.from_bytes(raw, "little")


def write_u16(handle, address: int, value: int) -> bool:
    return write_bytes(handle, address, (value & 0xFFFF).to_bytes(2, "little"))


def read_u8(handle, address: int) -> int | None:
    raw = read_bytes(handle, address, 1)
    if raw is None:
        return None
    return raw[0]


def write_u8(handle, address: int, value: int) -> bool:
    return write_bytes(handle, address, bytes([value & 0xFF]))


def read_float(handle, address: int) -> float | None:
    raw = read_bytes(handle, address, 4)
    if raw is None:
        return None
    import struct
    return struct.unpack("<f", raw)[0]


def write_float(handle, address: int, value: float) -> bool:
    import struct
    return write_bytes(handle, address, struct.pack("<f", value))


def find_rdram_base(handle) -> int | None:
    """Find the RDRAM base address in the game process.

    The PS2 recompiled game allocates a 256MB block for RDRAM.
    We look for a large committed memory region of that size,
    then verify by checking for known game data patterns.
    """
    RDRAM_BACKING = 256 * 1024 * 1024  # 256MB
    address = 0
    mbi = MEMORY_BASIC_INFORMATION()
    candidates = []

    while address < 0x7FFFFFFFFFFF:
        result = kernel32.VirtualQueryEx(handle, ctypes.c_void_p(address), byref(mbi), sizeof(mbi))
        if result == 0:
            break

        base_addr = mbi.BaseAddress or 0
        region_size = mbi.RegionSize or 0

        if (mbi.State & MEM_COMMIT) and region_size >= 32 * 1024 * 1024:
            alloc_base = mbi.AllocationBase or 0
            if alloc_base and alloc_base not in [c[0] for c in candidates]:
                total = _measure_allocation(handle, alloc_base)
                if total >= RDRAM_BACKING:
                    candidates.append((alloc_base, total))

        if region_size == 0:
            address += 0x10000
        else:
            new_address = base_addr + region_size
            if new_address <= address:
                address += 0x10000
            else:
                address = new_address

    for base, total in candidates:
        if _verify_rdram(handle, base):
            return base

    for base, total in candidates:
        return base

    return None


def _measure_allocation(handle, alloc_base: int) -> int:
    total = 0
    addr = alloc_base
    mbi = MEMORY_BASIC_INFORMATION()
    while True:
        result = kernel32.VirtualQueryEx(handle, ctypes.c_void_p(addr), byref(mbi), sizeof(mbi))
        if result == 0:
            break
        if (mbi.AllocationBase or 0) != alloc_base:
            break
        region_size = mbi.RegionSize or 0
        if region_size == 0:
            break
        total += region_size
        addr += region_size
    return total


def _verify_rdram(handle, base: int) -> bool:
    """Check known HCTP game data patterns at known PS2 addresses."""
    # Check the SYSTEM.CNF path marker at the beginning of the ELF area
    # The PS2 binary starts at 0x00100000 in RAM
    raw = read_bytes(handle, base + 0x100000, 16)
    if raw is None:
        return False
    # The recompiled code doesn't load the ELF there, but the game's data
    # structures should be initialized. Check for the rule table area.
    # Rule table at 0x45AF60: each entry is 0x20 bytes, ruleType 0 should have recognizable data
    raw = read_bytes(handle, base + 0x45AF60, 32)
    if raw is not None and raw != b'\x00' * 32:
        return True
    return False
