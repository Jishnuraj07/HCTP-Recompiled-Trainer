"""
HCTP Recompiled Trainer
WWE SmackDown! Here Comes the Pain - PC Trainer

External memory trainer for HCTP Recompiled (PS2Recomp Windows build).
Reads/writes game process memory at known PS2 RDRAM offsets.
"""
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

from memory import find_process, open_process, close_process, find_rdram_base
from cheats import (
    freeze_health, max_spirit, drain_spirit,
    max_damage_opponent, restore_stamina, set_money,
    read_match_info, get_num_chars, find_player_slots,
    fill_smackdown_meter, drain_smackdown_meter,
    easy_reversal, weaken_opponent_reversal,
    infinite_finisher, no_count_out,
    teleport_to_ring, teleport_opp_to_p1,
    get_char_position,
)

GAME_PROCESS = "WWE SmackDown"
VERSION = "1.1.0"


class TrainerApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(f"HCTP Recompiled Trainer v{VERSION}")
        self.root.geometry("700x850")
        self.root.resizable(False, False)
        self.root.configure(bg="#1a1a2e")

        self.handle = None
        self.rdram_base = None
        self.attached = False
        self.freeze_p1_health = False
        self.freeze_p1_spirit = False
        self.freeze_p1_stamina = False
        self.freeze_p1_finisher = False
        self.freeze_easy_reversal = False
        self.freeze_keep_in_ring = False
        self.freeze_active = False

        self._build_ui()
        self._start_freeze_thread()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"),
                        foreground="#e94560", background="#1a1a2e")
        style.configure("Sub.TLabel", font=("Segoe UI", 10),
                        foreground="#a0a0b0", background="#1a1a2e")
        style.configure("Status.TLabel", font=("Segoe UI", 10, "bold"),
                        foreground="#ff6b6b", background="#1a1a2e")
        style.configure("StatusOK.TLabel", font=("Segoe UI", 10, "bold"),
                        foreground="#51cf66", background="#1a1a2e")
        style.configure("Section.TLabelframe", background="#16213e",
                        foreground="#e94560")
        style.configure("Section.TLabelframe.Label", font=("Segoe UI", 11, "bold"),
                        foreground="#e94560", background="#16213e")
        style.configure("Cheat.TButton", font=("Segoe UI", 10),
                        padding=(12, 6))
        style.configure("Attach.TButton", font=("Segoe UI", 11, "bold"),
                        padding=(16, 8))
        style.configure("Info.TLabel", font=("Consolas", 9),
                        foreground="#c0c0d0", background="#0f3460")
        style.configure("Hot.TLabel", font=("Segoe UI", 9),
                        foreground="#ffa500", background="#1a1a2e")

        # Header
        header = tk.Frame(self.root, bg="#1a1a2e")
        header.pack(fill="x", padx=20, pady=(15, 5))
        ttk.Label(header, text="HCTP RECOMPILED TRAINER", style="Title.TLabel").pack()
        ttk.Label(header, text="WWE SmackDown! Here Comes the Pain - PC", style="Sub.TLabel").pack()

        # Status bar
        status_frame = tk.Frame(self.root, bg="#1a1a2e")
        status_frame.pack(fill="x", padx=20, pady=5)
        self.status_label = ttk.Label(status_frame, text="Not attached", style="Status.TLabel")
        self.status_label.pack(side="left")
        self.attach_btn = ttk.Button(status_frame, text="Attach to Game", style="Attach.TButton",
                                     command=self._attach)
        self.attach_btn.pack(side="right")

        # Hotkey info
        hk_frame = tk.Frame(self.root, bg="#1a1a2e")
        hk_frame.pack(fill="x", padx=20, pady=(0, 5))
        ttk.Label(hk_frame, text="F1=Health F2=Spirit F3=Stamina F4=KO Opp F5=$$$ F6=Finisher F7=Reversal F8=No Count-Out F9=In Ring",
                  style="Hot.TLabel").pack(anchor="w")

        # Player 1 cheats
        p1_frame = ttk.LabelFrame(self.root, text=" Player 1 (You) ", style="Section.TLabelframe")
        p1_frame.pack(fill="x", padx=20, pady=5)
        p1_inner = tk.Frame(p1_frame, bg="#16213e")
        p1_inner.pack(fill="x", padx=10, pady=8)

        btn_row1 = tk.Frame(p1_inner, bg="#16213e")
        btn_row1.pack(fill="x", pady=2)

        self.p1_health_var = tk.BooleanVar(value=False)
        self.p1_health_cb = ttk.Checkbutton(btn_row1, text="Infinite Health [F1]",
                                             variable=self.p1_health_var, command=self._toggle_p1_health)
        self.p1_health_cb.pack(side="left", padx=5)

        self.p1_spirit_var = tk.BooleanVar(value=False)
        self.p1_spirit_cb = ttk.Checkbutton(btn_row1, text="Max Spirit [F2]",
                                             variable=self.p1_spirit_var, command=self._toggle_p1_spirit)
        self.p1_spirit_cb.pack(side="left", padx=5)

        self.p1_stamina_var = tk.BooleanVar(value=False)
        self.p1_stamina_cb = ttk.Checkbutton(btn_row1, text="Infinite Stamina [F3]",
                                              variable=self.p1_stamina_var, command=self._toggle_p1_stamina)
        self.p1_stamina_cb.pack(side="left", padx=5)

        btn_row1b = tk.Frame(p1_inner, bg="#16213e")
        btn_row1b.pack(fill="x", pady=2)

        self.p1_finisher_var = tk.BooleanVar(value=False)
        self.p1_finisher_cb = ttk.Checkbutton(btn_row1b, text="Infinite Finisher [F6]",
                                               variable=self.p1_finisher_var, command=self._toggle_p1_finisher)
        self.p1_finisher_cb.pack(side="left", padx=5)

        self.p1_reversal_var = tk.BooleanVar(value=False)
        self.p1_reversal_cb = ttk.Checkbutton(btn_row1b, text="Easy Reversal [F7]",
                                               variable=self.p1_reversal_var, command=self._toggle_easy_reversal)
        self.p1_reversal_cb.pack(side="left", padx=5)

        btn_row2 = tk.Frame(p1_inner, bg="#16213e")
        btn_row2.pack(fill="x", pady=4)
        ttk.Button(btn_row2, text="Heal Now", style="Cheat.TButton",
                   command=lambda: self._one_shot(freeze_health, self._get_p1_slot())).pack(side="left", padx=5)
        ttk.Button(btn_row2, text="Fill SmackDown!", style="Cheat.TButton",
                   command=lambda: self._one_shot(fill_smackdown_meter, self._get_p1_slot())).pack(side="left", padx=5)
        ttk.Button(btn_row2, text="Fill Stamina", style="Cheat.TButton",
                   command=lambda: self._one_shot(restore_stamina, self._get_p1_slot())).pack(side="left", padx=5)

        # Opponent cheats
        opp_frame = ttk.LabelFrame(self.root, text=" Opponent ", style="Section.TLabelframe")
        opp_frame.pack(fill="x", padx=20, pady=5)
        opp_inner = tk.Frame(opp_frame, bg="#16213e")
        opp_inner.pack(fill="x", padx=10, pady=8)

        opp_row = tk.Frame(opp_inner, bg="#16213e")
        opp_row.pack(fill="x", pady=2)
        ttk.Button(opp_row, text="One-Hit KO [F4]", style="Cheat.TButton",
                   command=self._ko_first_opponent).pack(side="left", padx=5)
        ttk.Button(opp_row, text="Drain SmackDown!", style="Cheat.TButton",
                   command=self._drain_first_opponent).pack(side="left", padx=5)
        ttk.Button(opp_row, text="Weaken Reversals", style="Cheat.TButton",
                   command=self._weaken_first_opponent).pack(side="left", padx=5)

        opp_row2 = tk.Frame(opp_inner, bg="#16213e")
        opp_row2.pack(fill="x", pady=2)
        ttk.Button(opp_row2, text="KO All Opponents", style="Cheat.TButton",
                   command=self._ko_all_opponents).pack(side="left", padx=5)
        ttk.Button(opp_row2, text="Drain All SmackDown!", style="Cheat.TButton",
                   command=self._drain_all_opponents).pack(side="left", padx=5)
        ttk.Button(opp_row2, text="Heal Opponent", style="Cheat.TButton",
                   command=self._heal_first_opponent).pack(side="left", padx=5)

        opp_row3 = tk.Frame(opp_inner, bg="#16213e")
        opp_row3.pack(fill="x", pady=2)
        self.keep_in_ring_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opp_row3, text="Keep Opp In Ring [F9]",
                        variable=self.keep_in_ring_var, command=self._toggle_keep_in_ring).pack(side="left", padx=5)
        ttk.Button(opp_row3, text="Teleport Opp to Ring", style="Cheat.TButton",
                   command=self._teleport_opp_to_ring).pack(side="left", padx=5)

        # Match Rules & Season
        rules_frame = ttk.LabelFrame(self.root, text=" Match Rules & Season ", style="Section.TLabelframe")
        rules_frame.pack(fill="x", padx=20, pady=5)
        rules_inner = tk.Frame(rules_frame, bg="#16213e")
        rules_inner.pack(fill="x", padx=10, pady=8)

        rules_row = tk.Frame(rules_inner, bg="#16213e")
        rules_row.pack(fill="x", pady=2)
        ttk.Button(rules_row, text="Max Money ($999,999) [F5]", style="Cheat.TButton",
                   command=self._max_money).pack(side="left", padx=5)
        ttk.Button(rules_row, text="No Count-Out [F8]", style="Cheat.TButton",
                   command=self._no_count_out).pack(side="left", padx=5)

        # Match info display
        info_frame = ttk.LabelFrame(self.root, text=" Match Info ", style="Section.TLabelframe")
        info_frame.pack(fill="x", padx=20, pady=5)
        self.info_text = tk.Text(info_frame, height=10, bg="#0f3460", fg="#c0c0d0",
                                 font=("Consolas", 9), state="disabled", relief="flat",
                                 padx=8, pady=8)
        self.info_text.pack(fill="both", padx=5, pady=5)

        # Refresh info button
        ttk.Button(info_frame, text="Refresh Match Info", style="Cheat.TButton",
                   command=self._refresh_info).pack(pady=(0, 5))

        # Bind hotkeys
        self.root.bind("<F1>", lambda e: self._toggle_var(self.p1_health_var, self._toggle_p1_health))
        self.root.bind("<F2>", lambda e: self._toggle_var(self.p1_spirit_var, self._toggle_p1_spirit))
        self.root.bind("<F3>", lambda e: self._toggle_var(self.p1_stamina_var, self._toggle_p1_stamina))
        self.root.bind("<F4>", lambda e: self._ko_first_opponent())
        self.root.bind("<F5>", lambda e: self._max_money())
        self.root.bind("<F6>", lambda e: self._toggle_var(self.p1_finisher_var, self._toggle_p1_finisher))
        self.root.bind("<F7>", lambda e: self._toggle_var(self.p1_reversal_var, self._toggle_easy_reversal))
        self.root.bind("<F8>", lambda e: self._no_count_out())
        self.root.bind("<F9>", lambda e: self._toggle_var(self.keep_in_ring_var, self._toggle_keep_in_ring))

    def _toggle_var(self, var, callback):
        var.set(not var.get())
        callback()

    def _attach(self):
        if self.attached:
            self._detach()
            return

        pid = find_process(GAME_PROCESS)
        if pid is None:
            messagebox.showwarning("Not Found",
                                   "Game process not found.\n\n"
                                   "Make sure 'WWE SmackDown! Here Comes the Pain.exe' is running.")
            return

        handle = open_process(pid)
        if handle is None:
            messagebox.showerror("Error",
                                 "Could not open game process.\n"
                                 "Try running the trainer as Administrator.")
            return

        self.status_label.config(text="Searching for RDRAM...", style="Status.TLabel")
        self.root.update()

        rdram = find_rdram_base(handle)
        if rdram is None:
            close_process(handle)
            messagebox.showerror("Error",
                                 "Could not find game RDRAM in memory.\n"
                                 "Make sure a match is loaded or the game is past the main menu.")
            return

        self.handle = handle
        self.rdram_base = rdram
        self.attached = True
        self.status_label.config(text=f"Attached (PID {pid}, RDRAM 0x{rdram:X})", style="StatusOK.TLabel")
        self.attach_btn.config(text="Detach")
        self._refresh_info()

    def _detach(self):
        self.freeze_p1_health = False
        self.freeze_p1_spirit = False
        self.freeze_p1_stamina = False
        self.freeze_p1_finisher = False
        self.freeze_easy_reversal = False
        self.freeze_keep_in_ring = False
        self.p1_health_var.set(False)
        self.p1_spirit_var.set(False)
        self.p1_stamina_var.set(False)
        self.p1_finisher_var.set(False)
        self.p1_reversal_var.set(False)
        self.keep_in_ring_var.set(False)
        if self.handle:
            close_process(self.handle)
        self.handle = None
        self.rdram_base = None
        self.attached = False
        self.status_label.config(text="Not attached", style="Status.TLabel")
        self.attach_btn.config(text="Attach to Game")

    def _check_attached(self) -> bool:
        if not self.attached or not self.handle or self.rdram_base is None:
            messagebox.showinfo("Not Attached", "Attach to the game first.")
            return False
        return True

    def _one_shot(self, func, slot):
        if not self._check_attached():
            return
        ok = func(self.handle, self.rdram_base, slot)
        if not ok:
            self.status_label.config(text="Cheat failed - character may not be in a match", style="Status.TLabel")

    def _toggle_p1_health(self):
        self.freeze_p1_health = self.p1_health_var.get()

    def _toggle_p1_spirit(self):
        self.freeze_p1_spirit = self.p1_spirit_var.get()

    def _toggle_p1_stamina(self):
        self.freeze_p1_stamina = self.p1_stamina_var.get()

    def _toggle_p1_finisher(self):
        self.freeze_p1_finisher = self.p1_finisher_var.get()

    def _toggle_easy_reversal(self):
        self.freeze_easy_reversal = self.p1_reversal_var.get()

    def _no_count_out(self):
        if not self._check_attached():
            return
        ok = no_count_out(self.handle, self.rdram_base)
        if ok:
            self.status_label.config(text="Count-out disabled!", style="StatusOK.TLabel")
        else:
            self.status_label.config(text="No count-out failed", style="Status.TLabel")

    def _toggle_keep_in_ring(self):
        self.freeze_keep_in_ring = self.keep_in_ring_var.get()

    def _teleport_opp_to_ring(self):
        if not self._check_attached():
            return
        opps = self._get_opp_slots()
        for opp in opps:
            teleport_to_ring(self.handle, self.rdram_base, opp)
        self.status_label.config(text="Opponents teleported to ring!", style="StatusOK.TLabel")

    def _ko_first_opponent(self):
        if not self._check_attached():
            return
        opps = self._get_opp_slots()
        if opps:
            self._one_shot(max_damage_opponent, opps[0])

    def _drain_first_opponent(self):
        if not self._check_attached():
            return
        opps = self._get_opp_slots()
        if opps:
            self._one_shot(drain_smackdown_meter, opps[0])

    def _weaken_first_opponent(self):
        if not self._check_attached():
            return
        opps = self._get_opp_slots()
        if opps:
            self._one_shot(weaken_opponent_reversal, opps[0])

    def _heal_first_opponent(self):
        if not self._check_attached():
            return
        opps = self._get_opp_slots()
        if opps:
            self._one_shot(freeze_health, opps[0])

    def _ko_all_opponents(self):
        if not self._check_attached():
            return
        for opp in self._get_opp_slots():
            max_damage_opponent(self.handle, self.rdram_base, opp)

    def _drain_all_opponents(self):
        if not self._check_attached():
            return
        for opp in self._get_opp_slots():
            drain_smackdown_meter(self.handle, self.rdram_base, opp)

    def _max_money(self):
        if not self._check_attached():
            return
        ok = set_money(self.handle, self.rdram_base, 999999)
        if not ok:
            self.status_label.config(text="Money cheat failed - may need to be in Season Mode", style="Status.TLabel")

    def _refresh_info(self):
        if not self._check_attached():
            return
        info = read_match_info(self.handle, self.rdram_base)
        lines = []
        lines.append(f"Characters in match: {info['num_chars']}")
        lines.append(f"Game paused: {info['paused']}")
        lines.append("")
        p1_idx, opp_idxs = find_player_slots(self.handle, self.rdram_base)
        for i, ch in enumerate(info.get("chars", [])):
            if ch is None:
                lines.append(f"  Slot {i}: (empty)")
                continue
            ms = ch.get("match_slot", "?")
            if i == p1_idx:
                tag = "P1 (You)"
            elif i in opp_idxs:
                tag = "CPU/Opp"
            else:
                tag = "Other"
            lines.append(f"  g_pChar[{i}] slot={ms} [{tag}]  Roster #{ch.get('roster_id', '?')}")
            h = ch.get("health")
            sp = ch.get("spirit")
            st = ch.get("stamina")
            sp_st = ch.get("spirit_state", 0)
            sp_names = {0: "Normal", 1: "SPECIAL!", 2: "Danger"}
            lines.append(f"    Health: {h:.1f}" if h is not None else "    Health: ?")
            lines.append(f"    Spirit: {sp:.1f} ({sp_names.get(sp_st, '?')})" if sp is not None else "    Spirit: ?")
            lines.append(f"    Stamina: {st:.1f}" if st is not None else "    Stamina: ?")
            dmg_parts = []
            for name in ["head", "body", "larm", "rarm", "lleg", "rleg"]:
                v = ch.get(name)
                if v is not None:
                    dmg_parts.append(f"{name}={v:.0f}")
            if dmg_parts:
                lines.append(f"    Body DMG: {', '.join(dmg_parts)}")
            lines.append("")

        self.info_text.config(state="normal")
        self.info_text.delete("1.0", "end")
        self.info_text.insert("1.0", "\n".join(lines))
        self.info_text.config(state="disabled")

    def _get_p1_slot(self) -> int:
        if not self.attached or not self.handle or self.rdram_base is None:
            return 0
        p1, _ = find_player_slots(self.handle, self.rdram_base)
        return p1 if p1 is not None else 0

    def _get_opp_slots(self) -> list[int]:
        if not self.attached or not self.handle or self.rdram_base is None:
            return [1]
        _, opps = find_player_slots(self.handle, self.rdram_base)
        return opps if opps else [1]

    def _start_freeze_thread(self):
        def freeze_loop():
            while self.freeze_active:
                if self.attached and self.handle and self.rdram_base is not None:
                    try:
                        p1, opps = find_player_slots(self.handle, self.rdram_base)
                        if p1 is None:
                            p1 = 0
                        if self.freeze_p1_health:
                            freeze_health(self.handle, self.rdram_base, p1)
                        if self.freeze_p1_spirit:
                            fill_smackdown_meter(self.handle, self.rdram_base, p1)
                        if self.freeze_p1_stamina:
                            restore_stamina(self.handle, self.rdram_base, p1)
                        if self.freeze_p1_finisher:
                            infinite_finisher(self.handle, self.rdram_base, p1)
                        if self.freeze_easy_reversal:
                            easy_reversal(self.handle, self.rdram_base, p1)
                            for opp in opps:
                                weaken_opponent_reversal(self.handle, self.rdram_base, opp)
                        if self.freeze_keep_in_ring:
                            for opp in opps:
                                pos = get_char_position(self.handle, self.rdram_base, opp)
                                if pos is not None:
                                    x, z = pos
                                    if abs(x) > 15.0 or abs(z) > 15.0:
                                        teleport_to_ring(self.handle, self.rdram_base, opp)
                    except Exception:
                        pass
                time.sleep(0.05)

        self.freeze_active = True
        t = threading.Thread(target=freeze_loop, daemon=True)
        t.start()

    def _on_close(self):
        self.freeze_active = False
        if self.handle:
            close_process(self.handle)
        self.root.destroy()

    def run(self):
        if "--auto-attach" in sys.argv:
            self.root.after(500, self._attach)
        self.root.mainloop()


if __name__ == "__main__":
    app = TrainerApp()
    app.run()
