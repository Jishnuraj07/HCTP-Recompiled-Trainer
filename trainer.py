"""
HCTP Recompiled Trainer
WWE SmackDown! Here Comes the Pain - PC Trainer

External memory trainer for HCTP Recompiled (PS2Recomp Windows build).
Reads/writes game process memory at known PS2 RDRAM offsets.
"""
import ctypes
import threading
import time
import tkinter as tk

from memory import find_process, open_process, close_process, find_rdram_base, read_u32
from cheats import (
    ADDR_NCHAR, HP_PARTS,
    heal, one_hit_ko, set_money, read_match_info, find_player_slots,
    fill_smackdown_meter, drain_smackdown_meter,
    no_count_out, teleport_to_ring, is_outside_ring,
)

GAME_PROCESS = "WWE SmackDown"
VERSION = "1.3.0"

BG = "#0e1014"
SURFACE = "#171a21"
SURFACE_2 = "#20242d"
BORDER = "#2b303b"
TEXT = "#e8eaf0"
MUTED = "#8a92a6"
ACCENT = "#e94560"
OPP_TAG = "#3d4454"
GOLD = "#f5b301"
GOOD = "#3ecf8e"
WARN = "#f5a623"
BAD = "#ef4d5a"
FONT = "Segoe UI"

CARD_W = 500
CARD_H = 84  # one wrestler card plus the gap below it

VK_F = {n: 0x6F + n for n in range(1, 13)}  # VK_F1 = 0x70
_user32 = ctypes.windll.user32


def shade(color: str, amount: float = 0.12) -> str:
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{int(v + (255 - v) * amount):02x}" for v in (r, g, b))


def hp_color(ratio: float) -> str:
    return GOOD if ratio > 0.6 else WARN if ratio > 0.3 else BAD


def rounded_rect(c: tk.Canvas, x0, y0, x1, y1, r, **kw):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
           x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return c.create_polygon(pts, smooth=True, **kw)


class FlatButton(tk.Label):
    def __init__(self, parent, text, command, color=SURFACE_2, fg=TEXT):
        super().__init__(parent, text=text, bg=color, fg=fg, font=(FONT, 9, "bold"),
                         padx=14, pady=7, cursor="hand2")
        self._color = color
        self.bind("<Button-1>", lambda e: command())
        self.bind("<Enter>", lambda e: self.config(bg=shade(self._color)))
        self.bind("<Leave>", lambda e: self.config(bg=self._color))

    def restyle(self, text, color, fg=TEXT):
        self._color = color
        self.config(text=text, bg=color, fg=fg)


class Toggle(tk.Frame):
    def __init__(self, parent, text, hotkey, on_change, bg=SURFACE):
        super().__init__(parent, bg=bg, cursor="hand2")
        self.value = False
        self.on_change = on_change
        self.switch = tk.Canvas(self, width=34, height=18, bg=bg, highlightthickness=0)
        self.switch.pack(side="left")
        parts = [self, self.switch, tk.Label(self, text=text, bg=bg, fg=TEXT, font=(FONT, 10))]
        parts[-1].pack(side="left", padx=(8, 6))
        if hotkey:
            parts.append(tk.Label(self, text=hotkey, bg=SURFACE_2, fg=MUTED, font=("Consolas", 8), padx=5))
            parts[-1].pack(side="left")
        for w in parts:
            w.bind("<Button-1>", lambda e: self.toggle())
        self._draw()

    def toggle(self):
        self.set(not self.value)
        self.on_change(self.value)

    def set(self, value: bool):
        self.value = value
        self._draw()

    def _draw(self):
        c = self.switch
        c.delete("all")
        rounded_rect(c, 1, 1, 33, 17, 8, fill=ACCENT if self.value else BORDER, outline="")
        x = 25 if self.value else 9
        c.create_oval(x - 6, 3, x + 6, 15, fill=TEXT, outline="")


def section(parent, title):
    outer = tk.Frame(parent, bg=BG)
    outer.pack(fill="x", padx=16, pady=(12, 0))
    tk.Label(outer, text=title.upper(), bg=BG, fg=MUTED, font=(FONT, 8, "bold")).pack(anchor="w", pady=(0, 4))
    card = tk.Frame(outer, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
    card.pack(fill="x")
    inner = tk.Frame(card, bg=SURFACE)
    inner.pack(fill="x", padx=12, pady=12)
    return inner


def row(parent, pady=(10, 0)):
    f = tk.Frame(parent, bg=SURFACE)
    f.pack(fill="x", pady=pady)
    return f


def draw_empty(c: tk.Canvas, text: str):
    rounded_rect(c, 0, 0, CARD_W, CARD_H - 8, 8, fill=SURFACE_2, outline="")
    c.create_text(CARD_W / 2, (CARD_H - 8) / 2, text=text, fill=MUTED, font=(FONT, 9))


def draw_wrestler(c: tk.Canvas, y: int, tag: str, tag_color: str, ch: dict):
    w = CARD_W
    rounded_rect(c, 0, y, w, y + CARD_H - 8, 8, fill=SURFACE_2, outline="")
    t = c.create_text(20, y + 17, text=tag, fill="white", font=(FONT, 8, "bold"), anchor="w")
    x0, y0, x1, y1 = c.bbox(t)
    c.tag_lower(rounded_rect(c, x0 - 8, y0 - 2, x1 + 8, y1 + 2, 8, fill=tag_color, outline=""), t)
    c.create_text(x1 + 18, y + 17, text=f"Roster #{ch['roster_id']}", fill=MUTED, font=(FONT, 9), anchor="w")

    hp = ch.get("hp")
    if hp:
        cur, mx = hp
        ratio = sum(cur) / max(sum(mx), 1)
        c.create_text(w - 12, y + 17, text=f"{round(ratio * 100)}%", fill=hp_color(ratio),
                      font=(FONT, 13, "bold"), anchor="e")
        col = (w - 24) / 4
        for k, (name, cv, mv) in enumerate(zip(HP_PARTS, cur, mx)):
            bx, bw = 12 + k * col, col - 12
            r = max(0.0, min(1.0, cv / mv)) if mv > 0 else 0.0
            c.create_text(bx, y + 36, text=name.upper(), fill=MUTED, font=(FONT, 7, "bold"), anchor="w")
            c.create_text(bx + bw, y + 36, text=str(cv), fill=TEXT, font=(FONT, 7), anchor="e")
            rounded_rect(c, bx, y + 43, bx + bw, y + 49, 3, fill=BORDER, outline="")
            if r > 0:
                rounded_rect(c, bx, y + 43, bx + max(bw * r, 6), y + 49, 3, fill=hp_color(r), outline="")

    sd = ch.get("smackdown")
    if sd:
        stock, smax, part = sd
        smax = smax if 0 < smax <= 9 else 5
        c.create_text(12, y + 63, text="SMACKDOWN!", fill=MUTED, font=(FONT, 7, "bold"), anchor="w")
        px = 86
        for i in range(smax):
            on = i < stock
            rounded_rect(c, px, y + 57, px + 16, y + 69, 3, fill=GOLD if on else BORDER, outline="")
            c.create_text(px + 8, y + 63, text="S", fill=BG if on else MUTED, font=(FONT, 7, "bold"))
            px += 20
        m0 = px + 6
        rounded_rect(c, m0, y + 60, w - 12, y + 66, 3, fill=BORDER, outline="")
        fill = max(0.0, min(1.0, part / 100))
        if fill > 0:
            rounded_rect(c, m0, y + 60, m0 + max((w - 12 - m0) * fill, 6), y + 66, 3, fill=ACCENT, outline="")


class TrainerApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(f"HCTP Recompiled Trainer v{VERSION}")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)

        self.handle = None
        self.rdram_base = None
        self.freeze = {"health": False, "smackdown": False, "ring": False}
        self.running = True
        self._keys_down = set()
        self._toast_job = None

        self._build_ui()
        self._dark_title_bar()
        self.hotkeys = {
            1: self.t_health.toggle,
            2: self.t_sd.toggle,
            4: lambda: self._act(one_hit_ko, "opp", "Opponent down to 1 HP"),
            5: self._max_money,
            8: self._no_count_out,
            9: self.t_ring.toggle,
        }
        threading.Thread(target=self._freeze_loop, daemon=True).start()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(300, self._attach)
        self.root.after(250, self._refresh_loop)
        self.root.after(40, self._poll_hotkeys)

    @property
    def attached(self) -> bool:
        return self.handle is not None and self.rdram_base is not None

    # --- UI ---

    def _build_ui(self):
        root = self.root
        header = tk.Frame(root, bg=BG)
        header.pack(fill="x", padx=16, pady=(14, 0))
        title = tk.Frame(header, bg=BG)
        title.pack(side="left")
        tk.Label(title, text="HCTP TRAINER", bg=BG, fg=TEXT, font=(FONT, 15, "bold")).pack(anchor="w")
        tk.Label(title, text="SmackDown! Here Comes the Pain · Recompiled", bg=BG, fg=MUTED,
                 font=(FONT, 9)).pack(anchor="w")
        self.attach_btn = FlatButton(header, "Attach", self._toggle_attach, color=ACCENT, fg="white")
        self.attach_btn.pack(side="right")
        self.status = tk.Label(header, text="", bg=BG, font=(FONT, 9, "bold"))
        self.status.pack(side="right", padx=12)

        you = section(root, "You")
        self.p1_canvas = tk.Canvas(you, width=CARD_W, height=CARD_H - 8, bg=SURFACE, highlightthickness=0)
        self.p1_canvas.pack(anchor="w")
        r = row(you, (12, 0))
        self.t_health = Toggle(r, "Infinite Health", "F1", lambda v: self._set_freeze("health", v))
        self.t_health.pack(side="left")
        self.t_sd = Toggle(r, "Infinite SmackDown!", "F2", lambda v: self._set_freeze("smackdown", v))
        self.t_sd.pack(side="left", padx=(28, 0))
        r = row(you)
        FlatButton(r, "Heal now", lambda: self._act(heal, "p1", "Healed")).pack(side="left")
        FlatButton(r, "Fill SmackDown!", lambda: self._act(fill_smackdown_meter, "p1", "SmackDown! filled")
                   ).pack(side="left", padx=6)

        opp = section(root, "Opponents")
        self.opp_canvas = tk.Canvas(opp, width=CARD_W, height=CARD_H - 8, bg=SURFACE, highlightthickness=0)
        self.opp_canvas.pack(anchor="w")
        r = row(opp, (12, 0))
        FlatButton(r, "One-hit KO  F4", lambda: self._act(one_hit_ko, "opp", "Opponent down to 1 HP"),
                   color=ACCENT, fg="white").pack(side="left")
        FlatButton(r, "KO all", lambda: self._act(one_hit_ko, "opps", "Every opponent down to 1 HP")
                   ).pack(side="left", padx=6)
        FlatButton(r, "Drain SmackDown!", lambda: self._act(drain_smackdown_meter, "opps", "SmackDown! drained")
                   ).pack(side="left")
        FlatButton(r, "Heal", lambda: self._act(heal, "opp", "Opponent healed")).pack(side="left", padx=6)
        r = row(opp, (12, 0))
        self.t_ring = Toggle(r, "Keep in ring", "F9", lambda v: self._set_freeze("ring", v))
        self.t_ring.pack(side="left")
        FlatButton(r, "Teleport to ring", lambda: self._act(teleport_to_ring, "opps", "Opponents back in the ring")
                   ).pack(side="right")

        match = section(root, "Match")
        r = row(match, (0, 0))
        FlatButton(r, "No count-out  F8", self._no_count_out).pack(side="left")
        FlatButton(r, "Max money  F5", self._max_money).pack(side="left", padx=6)

        footer = tk.Frame(root, bg=BG)
        footer.pack(fill="x", padx=16, pady=(12, 14))
        self.toast = tk.Label(footer, text="Hotkeys work while you're in the game", bg=BG, fg=MUTED,
                              font=(FONT, 9))
        self.toast.pack(side="left")
        Toggle(footer, "On top", None, lambda v: self.root.attributes("-topmost", v), bg=BG).pack(side="right")

    def _dark_title_bar(self):
        self.root.update_idletasks()
        hwnd = _user32.GetParent(self.root.winfo_id())
        on = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(on), ctypes.sizeof(on))

    def _toast(self, text: str, color: str = MUTED):
        self.toast.config(text=text, fg=color)
        if self._toast_job:
            self.root.after_cancel(self._toast_job)
        self._toast_job = self.root.after(3000, lambda: self.toast.config(
            text="Hotkeys work while you're in the game", fg=MUTED))

    def _draw_cards(self, p1: dict | None, opps: list[dict], empty_text: str):
        c = self.p1_canvas
        c.delete("all")
        if p1:
            draw_wrestler(c, 0, "YOU", ACCENT, p1)
        else:
            draw_empty(c, empty_text)
        c = self.opp_canvas
        c.config(height=max(len(opps), 1) * CARD_H - 8)
        c.delete("all")
        if not opps:
            draw_empty(c, empty_text)
        for k, ch in enumerate(opps):
            draw_wrestler(c, k * CARD_H, f"OPP {k + 1}" if len(opps) > 1 else "OPP", OPP_TAG, ch)

    def _update_view(self):
        if not self.attached:
            self.status.config(text="● Not attached", fg=BAD)
            self._draw_cards(None, [], "Start the game, then press Attach")
            return
        if read_u32(self.handle, self.rdram_base + ADDR_NCHAR) is None:
            self._detach()
            self._toast("Game closed", WARN)
            return
        info = read_match_info(self.handle, self.rdram_base)
        chars = {c["index"]: c for c in info["chars"] if c and not c["referee"]}
        if not chars:
            self.status.config(text="● Connected · no match", fg=WARN)
            self._draw_cards(None, [], "Waiting for a match…")
            return
        p1, opps = find_player_slots(self.handle, self.rdram_base)
        paused = bool(info["paused"])
        self.status.config(text="● Paused" if paused else "● In match", fg=WARN if paused else GOOD)
        self._draw_cards(chars.get(p1), [chars[i] for i in opps if i in chars], "Waiting for a match…")

    def _refresh_loop(self):
        if not self.running:
            return
        try:
            self._update_view()
        finally:
            self.root.after(250, self._refresh_loop)

    def _poll_hotkeys(self):
        if not self.running:
            return
        for n, action in self.hotkeys.items():
            down = bool(_user32.GetAsyncKeyState(VK_F[n]) & 0x8000)
            if down and n not in self._keys_down:
                action()
            (self._keys_down.add if down else self._keys_down.discard)(n)
        self.root.after(40, self._poll_hotkeys)

    # --- Actions ---

    def _toggle_attach(self):
        if self.attached:
            self._detach()
            self._toast("Detached")
        else:
            self._attach(manual=True)

    def _attach(self, manual: bool = False):
        pid = find_process(GAME_PROCESS)
        handle = open_process(pid) if pid else None
        base = find_rdram_base(handle) if handle else None
        if base is None:
            if handle:
                close_process(handle)
            if manual:
                msg = ("Game isn't running" if not pid else
                       "Can't open the game. Run the trainer as administrator" if not handle else
                       "Game memory not found yet. Try again past the title screen")
                self._toast(msg, BAD)
            return
        self.handle, self.rdram_base = handle, base
        self.attach_btn.restyle("Detach", SURFACE_2)
        self._toast(f"Attached to the game (PID {pid})", GOOD)
        self._update_view()

    def _detach(self):
        for key, toggle in (("health", self.t_health), ("smackdown", self.t_sd), ("ring", self.t_ring)):
            self.freeze[key] = False
            toggle.set(False)
        if self.handle:
            close_process(self.handle)
        self.handle = None
        self.rdram_base = None
        self.attach_btn.restyle("Attach", ACCENT, "white")

    def _set_freeze(self, key: str, value: bool):
        self.freeze[key] = value

    def _act(self, fn, who: str, done: str):
        if not self.attached:
            self._toast("Attach to the game first", BAD)
            return
        p1, opps = find_player_slots(self.handle, self.rdram_base)
        slots = {"p1": [p1], "opp": opps[:1], "opps": opps}[who]
        if not slots or not all([fn(self.handle, self.rdram_base, s) for s in slots]):
            self._toast("No match running", WARN)
            return
        self._toast(done, GOOD)
        self._update_view()

    def _no_count_out(self):
        if not self.attached:
            self._toast("Attach to the game first", BAD)
        elif no_count_out(self.handle, self.rdram_base):
            self._toast("Count-out disabled", GOOD)
        else:
            self._toast("Couldn't disable count-out", BAD)

    def _max_money(self):
        if not self.attached:
            self._toast("Attach to the game first", BAD)
        elif set_money(self.handle, self.rdram_base, 999999):
            self._toast("Money set to $999,999", GOOD)
        else:
            self._toast("Money cheat failed. It needs Season mode", WARN)

    def _freeze_loop(self):
        while self.running:
            h, base = self.handle, self.rdram_base
            if h is not None and base is not None and any(self.freeze.values()):
                try:
                    p1, opps = find_player_slots(h, base)
                    if self.freeze["health"]:
                        heal(h, base, p1)
                    if self.freeze["smackdown"]:
                        fill_smackdown_meter(h, base, p1)
                    if self.freeze["ring"]:
                        for opp in opps:
                            if is_outside_ring(h, base, opp):
                                teleport_to_ring(h, base, opp)
                except Exception:
                    pass
            time.sleep(0.05)

    def _on_close(self):
        self.running = False
        if self.handle:
            close_process(self.handle)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    TrainerApp().run()
