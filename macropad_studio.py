#!/usr/bin/env python3
"""Moderní editor KeySettings.py pro MacroPad (CircuitPython).

Spuštění:        python macropad_editor.py
Závislosti:      pip install pyserial customtkinter pillow
"""
import ast
import copy
import math
import shutil
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, simpledialog

import customtkinter as ctk
from PIL import Image

# Nastavení moderního tmavého motivu
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


def resource_path(filename):
    base = getattr(sys, "_MEIPASS", Path(__file__).parent)
    return Path(base) / filename


KEYS = (
    ["CONTROL", "SHIFT", "ALT", "WINDOWS", "RIGHT_ALT", "RIGHT_CONTROL", "RIGHT_SHIFT"]
    + [chr(c) for c in range(ord("A"), ord("Z") + 1)]
    + "ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE ZERO".split()
    + [f"F{i}" for i in range(1, 25)]
    + ("ENTER ESCAPE BACKSPACE TAB SPACEBAR MINUS EQUALS LEFT_BRACKET RIGHT_BRACKET "
       "BACKSLASH POUND SEMICOLON QUOTE GRAVE_ACCENT COMMA PERIOD FORWARD_SLASH CAPS_LOCK "
       "PRINT_SCREEN SCROLL_LOCK PAUSE INSERT HOME PAGE_UP DELETE END PAGE_DOWN "
       "RIGHT_ARROW LEFT_ARROW DOWN_ARROW UP_ARROW APPLICATION KEYPAD_NUMLOCK "
       "KEYPAD_FORWARD_SLASH KEYPAD_ASTERISK KEYPAD_MINUS KEYPAD_PLUS KEYPAD_ENTER "
       "KEYPAD_ONE KEYPAD_TWO KEYPAD_THREE KEYPAD_FOUR KEYPAD_FIVE KEYPAD_SIX "
       "KEYPAD_SEVEN KEYPAD_EIGHT KEYPAD_NINE KEYPAD_ZERO KEYPAD_PERIOD").split()
)
MEDIA = ("PLAY_PAUSE SCAN_NEXT_TRACK SCAN_PREVIOUS_TRACK STOP MUTE VOLUME_INCREMENT "
         "VOLUME_DECREMENT BRIGHTNESS_INCREMENT BRIGHTNESS_DECREMENT RECORD "
         "FAST_FORWARD REWIND EJECT").split()

NONE, COMBO, MEDIAKEY, TEXT, SEQ = (
    "Nic",
    "Zkratka / klávesa",
    "Multimédia",
    "Napsat text",
    "Klávesy po sobě",
)
WHEEL = "Kolečko myši"

# Výchozí barvy podle DisplayGraphics.py
DEFAULT_BTN_BG = (0, 0, 96)       # 0x000060
DEFAULT_BTN_FG = (255, 255, 255)  # 0xFFFFFF
MAX_DISPLAY_CHARS = 7  # XXXXXXX – max. délka, která se bez přesahu vejde do obdélníku na displeji


# ---------------------------------------------------------------- KeySettings.py
class Sym(str):
    """Odkaz typu Keycode.A, který se má do souboru zapsat bez uvozovek."""


def _eval(node):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Tuple):
        return tuple(_eval(e) for e in node.elts)
    if isinstance(node, ast.List):
        return [_eval(e) for e in node.elts]
    if isinstance(node, ast.Dict):
        return {_eval(k): _eval(v) for k, v in zip(node.keys, node.values)}
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return Sym(f"{node.value.id}.{node.attr}")
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_eval(node.operand)
    raise ValueError(f"Řádek {node.lineno}: tenhle zápis editor neumí.")


def parse(source):
    """Vrátí (text před KeyMap, KeyMap, text za KeyMap). Soubor se nespouští."""
    source = source.lstrip("\ufeff").replace("\r\n", "\n")
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "KeyMap":
            lines = source.split("\n")
            head = "\n".join(lines[: node.lineno - 1])
            tail = "\n".join(lines[node.end_lineno :])
            return head, _eval(node.value), tail
    raise ValueError("V souboru není proměnná KeyMap.")


def _fmt(v, ind=0):
    if isinstance(v, Sym):
        return str(v)
    pad, inner = " " * ind, " " * (ind + 4)
    if isinstance(v, dict):
        if not v:
            return "{}"
        rows = [f"{inner}{k!r}: {_fmt(x, ind + 4)}," for k, x in v.items()]
        return "{\n" + "\n".join(rows) + f"\n{pad}}}"
    if isinstance(v, list) and any(isinstance(x, (dict, list)) for x in v):
        rows = [f"{inner}{_fmt(x, ind + 4)}," for x in v]
        return "[\n" + "\n".join(rows) + f"\n{pad}]"
    if isinstance(v, list):
        return "[" + ", ".join(_fmt(x) for x in v) + "]"
    if isinstance(v, tuple):
        return "(" + ", ".join(_fmt(x) for x in v) + ("," if len(v) == 1 else "") + ")"
    return repr(v)


def dump(head, keymap, tail):
    text = (head + "\n" if head else "") + "KeyMap = " + _fmt(keymap) + "\n" + tail
    return text.rstrip("\n") + "\n"


def _key(name):
    name = name.strip().upper()
    if name not in KEYS:
        raise ValueError(f"Neznámá klávesa: {name}")
    return Sym("Keycode." + name)


def decode(kind, text):
    """Hodnota z formuláře -> hodnota do KeyMap."""
    if kind == COMBO:
        keys = tuple(_key(p) for p in text.split("+") if p.strip())
        if not keys:
            raise ValueError("Zkratka je prázdná.")
        return keys[0] if len(keys) == 1 else keys
    if kind == SEQ:
        keys = [_key(p) for p in text.replace(",", " ").split()]
        if not keys:
            raise ValueError("Seznam kláves je prázdný.")
        return keys
    if kind == MEDIAKEY:
        if text not in MEDIA:
            raise ValueError("Vyber multimediální funkci.")
        return Sym("ConsumerControlCode." + text)
    return text


def encode(value):
    """Hodnota z KeyMap -> (typ, text do formuláře)."""
    short = lambda s: str(s).split(".")[-1]
    if value is None:
        return NONE, ""
    if isinstance(value, Sym):
        return (MEDIAKEY if value.startswith("Consumer") else COMBO), short(value)
    if isinstance(value, tuple):
        return COMBO, "+".join(map(short, value))
    if isinstance(value, list):
        return SEQ, " ".join(map(short, value))
    return TEXT, value


# ---------------------------------------------------------------- USB (raw REPL)
class Pad:
    def __init__(self, port):
        import serial
        self.s = serial.Serial(port, 115200, timeout=0.1, write_timeout=5)

    def _until(self, mark, timeout=8):
        data, end = b"", time.time() + timeout
        while not data.endswith(mark):
            data += self.s.read(1)
            if time.time() > end:
                raise IOError("Pad neodpovídá. Není otevřený v Thonny?")
        return data[: -len(mark)]

    def __enter__(self):
        self.s.write(b"\r\x03\x03")  # zastaví main.py
        time.sleep(0.5)
        self.s.reset_input_buffer()
        self.s.write(b"\r\x01")  # raw REPL
        self._until(b"raw REPL; CTRL-B to exit\r\n>")
        return self

    def __exit__(self, *exc):
        try:
            self.s.write(b"\x02")  # normální REPL
            time.sleep(0.2)
            self.s.write(b"\x04")  # soft reboot, main.py se spustí znovu
            time.sleep(0.2)
        finally:
            self.s.close()

    def run(self, code):
        data = code.encode()
        for i in range(0, len(data), 128):
            self.s.write(data[i : i + 128])
            time.sleep(0.01)
        self.s.write(b"\x04")
        self._until(b"OK")
        out = self._until(b"\x04")
        err = self._until(b"\x04")
        self._until(b">")
        if err:
            raise IOError(err.decode(errors="replace"))
        return out.decode()

    def read(self):
        return self.run("print(open('/KeySettings.py').read(), end='')").replace("\r\n", "\n")

    def write(self, text):
        data = text.encode()
        self.run(
            "import os, storage\ntry:\n f=open('/KeySettings.new','wb')\n"
            "except OSError:\n storage.remount('/', False)\n f=open('/KeySettings.new','wb')"
        )
        for i in range(0, len(data), 256):
            self.run(f"f.write({data[i:i + 256]!r})")
        self.run("f.close()")
        if int(self.run("print(os.stat('/KeySettings.new')[6])")) != len(data):
            raise IOError("Soubor se nepřenesl celý, původní zůstal beze změny.")
        self.run(
            "try:\n os.remove('/KeySettings.bak')\nexcept OSError:\n pass\n"
            "os.rename('/KeySettings.py','/KeySettings.bak')\n"
            "os.rename('/KeySettings.new','/KeySettings.py')"
        )


def find_port():
    try:
        from serial.tools import list_ports
    except ImportError:
        raise IOError("Chybí knihovna pyserial:  python -m pip install pyserial")
    ports = list(list_ports.comports())
    found = [p.device for p in ports if p.vid in (0x239A, 0x2E8A)]
    if len(found) == 1:
        return found[0]
    listing = "\n".join(f"{p.device}: {p.description}" for p in ports) or "žádné porty"
    return simpledialog.askstring(
        "Port",
        f"Zadej port padu (např. COM5):\n\n{listing}",
        initialvalue=found[0] if found else "",
    )


# ---------------------------------------------------------------- Moderní GUI prvky
def hexcol(c):
    return "#%02x%02x%02x" % tuple(c)


class RoundEncoder(tk.Canvas):
    """Vykreslí kruhový enkodér, volitelně s prstencem 8 NeoPixel LEDek."""

    def __init__(self, master, size, command, bg="#1e2128", dot=False, ring=False):
        super().__init__(
            master, width=size, height=size, bg=bg, highlightthickness=0, cursor="hand2"
        )
        self.size = size
        self.command = command
        self.dot = dot
        self.ring = ring
        self.bind("<Button-1>", lambda e: self.command())
        self.draw("#d2d6dc", "#111827", False, None)

    def draw(self, fill_hex, text_hex, selected, ring_color=None):
        self.delete("all")
        cx = cy = self.size // 2

        if self.ring:
            # Prstenec 8 LEDek kolem velkého enkodéru (indexy 12-19 v BSP)
            led_radius = self.size // 2 - 7
            led_size = 4
            led_hex = hexcol(ring_color) if ring_color else "#2d3340"
            for i in range(8):
                angle = math.radians(i * 45 - 90)
                lx = cx + led_radius * math.cos(angle)
                ly = cy + led_radius * math.sin(angle)
                self.create_oval(
                    lx - led_size, ly - led_size,
                    lx + led_size, ly + led_size,
                    fill=led_hex, outline="#111827", width=1,
                )
            pad = 15
        else:
            pad = 5

        outline = "#ef4444" if selected else "#4b5563"
        lw = 4 if selected else 2
        self.create_oval(
            pad, pad, self.size - pad, self.size - pad,
            fill=fill_hex, outline=outline, width=lw,
        )
        if self.dot:  # červená tečka jako na reálném velkém enkodéru
            r = max(5, (self.size - 2 * pad) // 10)
            dx, dy = cx, self.size - pad - r - 6
            self.create_oval(
                dx - r, dy - r, dx + r, dy + r,
                fill="#dc2626", outline="#991b1b", width=1,
            )


class ColorPick(ctk.CTkFrame):
    def __init__(self, master, on_change=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.value = None
        self.on_change = on_change
        self.btn = ctk.CTkButton(
            self,
            width=110,
            height=30,
            corner_radius=8,
            command=self.pick,
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        self.btn.pack(side="left", padx=(0, 6))
        self.reset_btn = ctk.CTkButton(
            self,
            text="✕",
            width=30,
            height=30,
            corner_radius=8,
            fg_color="#333742",
            hover_color="#4b5263",
            command=lambda: self.set(None, notify=True),
        )
        self.reset_btn.pack(side="left")
        self.set(None)

    def set(self, value, notify=False):
        self.value = value
        if value is None:
            self.btn.configure(
                text="výchozí",
                fg_color="#2b2f38",
                hover_color="#3a404c",
                text_color="#d1d5db",
            )
        else:
            light = sum(value) > 380
            hx = hexcol(value)
            self.btn.configure(
                text="%d, %d, %d" % value,
                fg_color=hx,
                hover_color=hx,
                text_color="#111111" if light else "#ffffff",
            )
        if notify and self.on_change:
            self.on_change(value)

    def pick(self):
        rgb, _ = colorchooser.askcolor(initialcolor=hexcol(self.value or (59, 130, 246)))
        if rgb:
            self.set(tuple(int(x) for x in rgb), notify=True)


class ActionEdit(ctk.CTkFrame):
    def __init__(self, master, kinds):
        super().__init__(master, fg_color="transparent")
        self.kind = tk.StringVar(value=NONE)
        self.text = tk.StringVar()
        self.locked = False

        self.box = ctk.CTkOptionMenu(
            self,
            variable=self.kind,
            values=kinds,
            width=165,
            height=32,
            command=self._on_kind,
        )
        self.box.grid(row=0, column=0, sticky="w")

        self.entry_combo = ctk.CTkComboBox(
            self,
            variable=self.text,
            values=MEDIA,
            width=220,
            height=32,
            button_color="#434959",
            button_hover_color="#525a6e",
        )
        self.entry_combo.grid(row=0, column=1, padx=8)

        self.entry_plain = ctk.CTkEntry(
            self,
            textvariable=self.text,
            width=220,
            height=32,
            corner_radius=6,
        )

        self.adder = ctk.CTkOptionMenu(
            self,
            values=["+ Klávesa"] + KEYS,
            width=135,
            height=32,
            fg_color="#333742",
            button_color="#434959",
            button_hover_color="#525a6e",
            command=self.add,
        )
        self.adder.grid(row=0, column=2)
        self.refresh()

    def _on_kind(self, _):
        self.text.set("")
        self.refresh()

    def add(self, val):
        if val == "+ Klávesa":
            return
        sep = "+" if self.kind.get() == COMBO else " "
        cur = self.text.get().strip()
        self.text.set(cur + sep + val if cur else val)
        self.adder.set("+ Klávesa")

    def set_locked(self, locked):
        self.locked = locked
        self.box.configure(state="disabled" if locked else "normal")
        self.refresh()

    def refresh(self):
        if self.locked:
            self.entry_combo.grid_forget()
            self.entry_plain.grid(row=0, column=1, padx=8)
            self.entry_plain.configure(state="disabled")
            self.adder.configure(state="disabled")
            return

        k = self.kind.get()
        if k == MEDIAKEY:
            self.entry_plain.grid_forget()
            self.entry_combo.grid(row=0, column=1, padx=8)
            self.entry_combo.configure(state="normal")
            self.adder.configure(state="disabled")
        elif k == NONE:
            self.entry_combo.grid_forget()
            self.entry_plain.grid(row=0, column=1, padx=8)
            self.entry_plain.configure(state="disabled")
            self.adder.configure(state="disabled")
        elif k in (COMBO, SEQ):
            self.entry_combo.grid_forget()
            self.entry_plain.grid(row=0, column=1, padx=8)
            self.entry_plain.configure(state="normal")
            self.adder.configure(state="normal")
        else:
            self.entry_combo.grid_forget()
            self.entry_plain.grid(row=0, column=1, padx=8)
            self.entry_plain.configure(state="normal")
            self.adder.configure(state="disabled")

    def set(self, value):
        k, t = encode(value)
        self.kind.set(k)
        self.text.set(t)
        self.refresh()

    def state_(self):
        return self.kind.get(), self.text.get()


# ---------------------------------------------------------------- Hlavní aplikace
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("MacroPad Studio")
        ico_file = resource_path("logo.ico")
        if ico_file.exists():
            try:
                self.iconbitmap(str(ico_file))
            except Exception:
                pass
        self.geometry("1060x920")
        self.minsize(1020, 880)
        self.configure(fg_color="#14161b")

        self.head = (
            "from adafruit_hid.keycode import Keycode\n"
            "from adafruit_hid.consumer_control_code import ConsumerControlCode\n"
        )
        self.tail = ""
        self.map = [{"Name": "BASIC", "Buttons": [], "Encoders": []}]
        self.path = None
        self.is_fresh = True
        self.bank = 0
        self.key = 0
        self.saved = copy.deepcopy(self.map)
        self.bank_buttons = []

        self.build()
        self.show_bank()
        self.protocol("WM_DELETE_WINDOW", self.quit_app)

    def build(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ---- Horní lišta (Toolbar) ----
        bar = ctk.CTkFrame(self, fg_color="#1c1f26", corner_radius=0, height=66)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        bar.pack_propagate(False)

        logo_file = resource_path("logo.png")
        if logo_file.exists():
            img = ctk.CTkImage(Image.open(logo_file), size=(36, 36))
            ctk.CTkLabel(bar, image=img, text="").pack(side="left", padx=(16, 6), pady=14)
            brand_pad = (2, 22)
        else:
            brand_pad = (18, 22)

        brand = ctk.CTkLabel(
            bar,
            text="MacroPad Studio",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color="#f3f4f6",
        )
        brand.pack(side="left", padx=brand_pad, pady=14)

        for text, cmd in (
            ("Otevřít", self.open_file),
            ("Uložit", self.save_file),
            ("Uložit jako", lambda: self.save_file(True)),
        ):
            ctk.CTkButton(
                bar,
                text=text,
                width=96,
                height=34,
                fg_color="#2a2f3a",
                hover_color="#383f4e",
                command=cmd,
            ).pack(side="left", padx=4, pady=14)

        ctk.CTkButton(
            bar,
            text="⬆  Nahrát do padu",
            width=145,
            height=34,
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            font=ctk.CTkFont(weight="bold"),
            command=self.send_pad,
        ).pack(side="right", padx=(6, 18), pady=14)

        ctk.CTkButton(
            bar,
            text="⬇  Načíst z padu",
            width=135,
            height=34,
            fg_color="#059669",
            hover_color="#047857",
            font=ctk.CTkFont(weight="bold"),
            command=self.load_pad,
        ).pack(side="right", padx=4, pady=14)

        # ---- Levý panel (Banky) ----
        left = ctk.CTkFrame(self, fg_color="#1c1f26", corner_radius=12, width=210)
        left.grid(row=1, column=0, sticky="nsew", padx=(16, 8), pady=16)
        left.grid_propagate(False)

        ctk.CTkLabel(
            left,
            text="BANKY (VRSTVY)",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#9ca3af",
        ).pack(anchor="w", padx=14, pady=(14, 6))

        self.banks_scroll = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self.banks_scroll.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        b_actions = ctk.CTkFrame(left, fg_color="transparent")
        b_actions.pack(fill="x", padx=10, pady=(0, 12))
        for text, cmd in (
            ("+ Nová banka", self.new_bank),
            ("⧉ Kopírovat", self.copy_bank),
            ("✕ Smazat", self.del_bank),
        ):
            ctk.CTkButton(
                b_actions,
                text=text,
                height=30,
                fg_color="#2a2f3a",
                hover_color="#383f4e",
                command=cmd,
            ).pack(fill="x", pady=2)

        move_row = ctk.CTkFrame(b_actions, fg_color="transparent")
        move_row.pack(fill="x", pady=(4, 0))
        ctk.CTkButton(
            move_row,
            text="▲ Nahoru",
            height=28,
            fg_color="#232730",
            hover_color="#333947",
            command=lambda: self.move_bank(-1),
        ).pack(side="left", expand=True, fill="x", padx=(0, 2))
        ctk.CTkButton(
            move_row,
            text="▼ Dolů",
            height=28,
            fg_color="#232730",
            hover_color="#333947",
            command=lambda: self.move_bank(1),
        ).pack(side="right", expand=True, fill="x", padx=(2, 0))

        # ---- Pravá část (Náhled MacroPadu + Nastavení) ----
        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew", padx=(8, 16), pady=16)
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)

        pad_card = ctk.CTkFrame(right, fg_color="#1c1f26", corner_radius=12)
        pad_card.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        header_row = ctk.CTkFrame(pad_card, fg_color="transparent")
        header_row.pack(fill="x", padx=18, pady=(14, 10))

        self.name = tk.StringVar()
        ctk.CTkLabel(header_row, text="Název banky:", text_color="#9ca3af").pack(side="left")
        ctk.CTkEntry(
            header_row,
            textvariable=self.name,
            width=210,
            height=30,
            corner_radius=8,
        ).pack(side="left", padx=(8, 22))

        ctk.CTkLabel(header_row, text="Barva enkodéru:", text_color="#9ca3af").pack(side="left")
        self.enc_color = ColorPick(header_row, on_change=lambda _c: self._refresh_encoder_ring())
        self.enc_color.pack(side="left", padx=8)

        # ---- Tělo reálného MacroPadu ----
        body_frame = ctk.CTkFrame(
            pad_card,
            fg_color="#1e2128",
            corner_radius=18,
            border_width=2,
            border_color="#323743",
        )
        body_frame.pack(padx=18, pady=(4, 16))

        keys_grid = ctk.CTkFrame(body_frame, fg_color="transparent")
        keys_grid.pack(side="left", padx=(18, 12), pady=16)

        self.buttons = [None] * 14
        for n in range(12):
            b = ctk.CTkButton(
                keys_grid,
                width=74,
                height=58,
                corner_radius=10,
                font=ctk.CTkFont(size=11, weight="bold"),
                command=lambda n=n: self.pick_key(n),
            )
            b.grid(row=n % 4, column=n // 4, padx=4, pady=4)
            self.buttons[n] = b

        right_hw = ctk.CTkFrame(body_frame, fg_color="transparent")
        right_hw.pack(side="left", padx=(8, 18), pady=16, fill="y")

        screen_bezel = ctk.CTkFrame(
            right_hw,
            width=205,
            height=115,
            fg_color="#0f1115",
            corner_radius=8,
            border_width=2,
            border_color="#2a2f3a",
        )
        screen_bezel.pack(pady=(0, 14))
        screen_bezel.pack_propagate(False)

        self.screen_title = ctk.CTkLabel(
            screen_bezel,
            text="BASIC",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#60a5fa",
        )
        self.screen_title.pack(pady=(22, 4))

        self.screen_sub = ctk.CTkLabel(
            screen_bezel,
            text="Vyber tlačítko...",
            font=ctk.CTkFont(size=11),
            text_color="#9ca3af",
        )
        self.screen_sub.pack()

        encs_row = ctk.CTkFrame(right_hw, fg_color="transparent")
        encs_row.pack(expand=True, fill="x")

        b_big = RoundEncoder(
            encs_row, size=128, command=lambda: self.pick_key(12), dot=True, ring=True
        )
        b_big.pack(side="left", padx=(0, 12))
        self.buttons[12] = b_big

        b_small = RoundEncoder(
            encs_row, size=68, command=lambda: self.pick_key(13), dot=False, ring=False
        )
        b_small.pack(side="left", anchor="n", pady=(18, 0))
        self.buttons[13] = b_small

        # ---- Spodní karta (Záložky Tlačítko / Enkodéry) ----
        tabs = ctk.CTkTabview(
            right,
            fg_color="#1c1f26",
            segmented_button_fg_color="#14161b",
            segmented_button_selected_color="#2563eb",
            segmented_button_selected_hover_color="#1d4ed8",
            corner_radius=12,
        )
        tabs.grid(row=1, column=0, sticky="nsew")

        f = tabs.add("Tlačítko")
        self.enc13_notice = ctk.CTkLabel(
            f,
            text="ℹ  Malý enkodér (#13): dlouhý stisk otevírá Menu bank a krátký ho zavírá (rezervováno v main.py).",
            text_color="#93c5fd",
            fg_color="#1e293b",
            corner_radius=6,
            font=ctk.CTkFont(size=12),
            anchor="w",
            padx=10,
            pady=6,
        )

        self.label = tk.StringVar()
        self.f_label = ctk.CTkEntry(f, textvariable=self.label, width=220, height=32, corner_radius=8)
        self.lbl_char_warn = ctk.CTkLabel(
            f,
            text=f"0/{MAX_DISPLAY_CHARS}",
            text_color="#9ca3af",
            font=ctk.CTkFont(size=12),
        )
        self.label.trace_add("write", lambda *_: self._update_label_check())
        self.lbl_display_name = ctk.CTkLabel(
            f, text="Popisek na displeji", text_color="#d1d5db", font=ctk.CTkFont(size=13)
        )
        self.main = ActionEdit(f, [NONE, COMBO, MEDIAKEY, TEXT, SEQ])
        self.long = ActionEdit(f, [NONE, COMBO, TEXT, SEQ])
        self.colors = {k: ColorPick(f) for k in ("Color", "PColor", "dbCol", "dtCol")}
        self.lbl_db = ctk.CTkLabel(
            f, text="Pozadí na displeji", text_color="#d1d5db", font=ctk.CTkFont(size=13)
        )
        self.lbl_dt = ctk.CTkLabel(
            f, text="Text na displeji", text_color="#d1d5db", font=ctk.CTkFont(size=13)
        )

        # Řádek 0: případné info pro malý enkodér
        self.enc13_notice.grid(row=0, column=0, columnspan=2, sticky="ew", padx=10, pady=(4, 8))
        self.enc13_notice.grid_remove()

        # Řádek 1: Popisek na displeji (u enkodérů se skryje)
        self.lbl_display_name.grid(row=1, column=0, sticky="w", pady=3, padx=(10, 18))
        self.f_label.grid(row=1, column=1, sticky="w", pady=3)
        self.lbl_char_warn.grid(row=1, column=1, sticky="w", padx=(232, 0), pady=3)
        

        rows = [
            (2, "Krátký stisk", self.main),
            (3, "Dlouhý stisk (1,5 s)", self.long),
            (4, "LED v klidu", self.colors["Color"]),
            (5, "LED při stisku", self.colors["PColor"]),
        ]
        for r, text, w in rows:
            ctk.CTkLabel(
                f, text=text, text_color="#d1d5db", font=ctk.CTkFont(size=13)
            ).grid(row=r, column=0, sticky="w", pady=3, padx=(10, 18))
            w.grid(row=r, column=1, sticky="w", pady=3)

        # Řádky 6 a 7: Barvy na displeji (u enkodérů se skryjí)
        self.lbl_db.grid(row=6, column=0, sticky="w", pady=3, padx=(10, 18))
        self.colors["dbCol"].grid(row=6, column=1, sticky="w", pady=3)
        self.lbl_dt.grid(row=7, column=0, sticky="w", pady=3, padx=(10, 18))
        self.colors["dtCol"].grid(row=7, column=1, sticky="w", pady=3)

        e = tabs.add("Enkodéry (otáčení)")
        self.encs = {}
        names = ("Velký doprava", "Velký doleva", "Malý doprava", "Malý doleva")
        for r, text in enumerate(names):
            ctk.CTkLabel(
                e,
                text=text,
                text_color="#d1d5db",
                font=ctk.CTkFont(size=13),
            ).grid(row=r, column=0, sticky="w", pady=6, padx=(10, 18))
            kind, val, mod = tk.StringVar(), tk.StringVar(), tk.StringVar()
            kbox = ctk.CTkOptionMenu(
                e,
                variable=kind,
                width=165,
                height=32,
                values=[NONE, MEDIAKEY, COMBO, WHEEL],
                command=lambda _v, i=r: (self.encs[i][1].set(""), self.enc_refresh(i)),
            )
            vbox = ctk.CTkComboBox(e, variable=val, width=220, height=32, values=[])
            mbox = ctk.CTkOptionMenu(
                e,
                variable=mod,
                width=130,
                height=32,
                values=["", "CONTROL", "SHIFT", "ALT", "WINDOWS"],
            )
            for c, w in enumerate((kbox, vbox, mbox), 1):
                w.grid(row=r, column=c, padx=4, pady=6)
            self.encs[r] = (kind, val, mod, vbox, mbox)

        ctk.CTkLabel(
            e,
            text="U kolečka myši je hodnota počet kroků (např. 1 nebo -1) a vpravo volitelně držená klávesa.\n"
                 "Poznámka: v otevřeném Menu bank slouží otáčení malým enkodérem k výběru vrstvy.",
            text_color="#9ca3af",
            font=ctk.CTkFont(size=12),
            justify="left",
        ).grid(row=4, column=0, columnspan=4, sticky="w", padx=10, pady=(12, 4))

        ctk.CTkLabel(
            self,
            text="Poznámka: main.py používá české Windows rozložení (keycode_win_cz / keyboard_layout_win_cz).",
            text_color="#6b7280",
            font=ctk.CTkFont(size=11),
        ).grid(row=2, column=0, columnspan=2, sticky="w", padx=18, pady=(0, 10))

    def _refresh_encoder_ring(self):
        b = self.button(12)
        col = b.get("Color") or (210, 214, 220)
        fg = (17, 24, 39) if sum(col) > 380 else (249, 250, 251)
        self.buttons[12].draw(hexcol(col), hexcol(fg), self.key == 12, self.enc_color.value)

    def enc_refresh(self, i):
        kind, _, _, vbox, mbox = self.encs[i]
        k = kind.get()
        if k == NONE:
            vbox.configure(values=[], state="disabled")
            mbox.configure(state="disabled")
        elif k == WHEEL:
            vbox.configure(values=["1", "-1"], state="normal")
            mbox.configure(state="normal")
        elif k == MEDIAKEY:
            vbox.configure(values=MEDIA, state="normal")
            mbox.configure(state="disabled")
        else:
            vbox.configure(values=KEYS, state="normal")
            mbox.configure(state="disabled")

    # ----- formulář <-> data
    def button(self, n):
        lst = self.map[self.bank].get("Buttons", [])
        return lst[n] if n < len(lst) else {}

    def key_state(self):
        return (
            self.label.get(),
            self.main.state_(),
            self.long.state_(),
            tuple(c.value for c in self.colors.values()),
        )

    def enc_state(self):
        return tuple(tuple(v.get() for v in self.encs[i][:3]) for i in range(4))

    def commit(self):
        try:
            bank = self.map[self.bank]
            key_new = None
            if self.key_state() != self.key_snap:
                b = dict(self.button(self.key))
                text, main, long_, cols = self.key_state()
                if self.key < 12 and (text or "Text" in b):
                    b["Text"] = text
                if main != self.key_snap[1]:
                    for k in ("Down", "Ctrl", "Short"):
                        b.pop(k, None)
                    if main[0] != NONE:
                        target = {COMBO: "Down", MEDIAKEY: "Ctrl"}.get(main[0], "Short")
                        b[target] = decode(*main)
                if self.key != 13 and long_ != self.key_snap[2]:
                    b.pop("Long", None)
                    if long_[0] != NONE:
                        b["Long"] = decode(*long_)
                for k, v in zip(self.colors, cols):
                    if v is None:
                        b.pop(k, None)
                    else:
                        b[k] = v
                key_new = b
            enc_new = None
            if self.enc_state() != self.enc_snap:
                flat = []
                for kind, val, mod in self.enc_state():
                    d = {}
                    if kind == MEDIAKEY:
                        d["Ctrl"] = decode(MEDIAKEY, val)
                    elif kind == COMBO:
                        d["Key"] = _key(val)
                    elif kind == WHEEL:
                        d["MouseW"] = int(val)
                        if mod:
                            d["KeyM"] = _key(mod)
                    flat.append(d)
                enc_new = [flat[0:2], flat[2:4]]
        except ValueError as err:
            messagebox.showerror("Chyba", str(err))
            return False

        if key_new is not None:
            lst = bank.setdefault("Buttons", [])
            while len(lst) <= self.key:
                lst.append({})
            lst[self.key] = key_new
        if enc_new is not None:
            bank["Encoders"] = enc_new
        name = self.name.get()
        if name or "Name" in bank:
            bank["Name"] = name
        if self.enc_color.value is not None:
            bank["EncColor"] = self.enc_color.value
        else:
            bank.pop("EncColor", None)
        self.show_bank()
        return True

    def _rebuild_bank_list(self):
        for w in self.bank_buttons:
            w.destroy()
        self.bank_buttons.clear()
        for i, b in enumerate(self.map):
            active = i == self.bank
            title = b.get("Name") or f"- {i:03d} -"
            btn = ctk.CTkButton(
                self.banks_scroll,
                text=title,
                anchor="w",
                height=34,
                corner_radius=8,
                fg_color="#2563eb" if active else "#232730",
                hover_color="#1d4ed8" if active else "#313744",
                font=ctk.CTkFont(size=13, weight="bold" if active else "normal"),
                command=lambda idx=i: self.pick_bank_idx(idx),
            )
            btn.pack(fill="x", pady=2)
            self.bank_buttons.append(btn)

    def show_bank(self):
        bank = self.map[self.bank]
        self.name.set(bank.get("Name", ""))
        self.enc_color.set(bank.get("EncColor"))
        self._rebuild_bank_list()

        encs = bank.get("Encoders", [])
        for i in range(4):
            enc, d = i // 2, i % 2
            s = encs[enc][d] if len(encs) > enc and len(encs[enc]) > d else {}
            kind, val, mod = self.encs[i][:3]
            mod.set("")
            if "MouseW" in s:
                kind.set(WHEEL)
                val.set(str(s["MouseW"]))
                mod.set(s.get("KeyM", "").split(".")[-1])
            elif "Ctrl" in s or "Key" in s:
                k, t = encode(s.get("Ctrl", s.get("Key")))
                kind.set(k)
                val.set(t)
            else:
                kind.set(NONE)
                val.set("")
            self.enc_refresh(i)
        self.enc_snap = self.enc_state()
        self.show_key()

    def show_key(self):
        bank = self.map[self.bank]
        self.screen_title.configure(text=bank.get("Name") or f"Banka {self.bank + 1}")
        cur_b = self.button(self.key)
        cur_name = cur_b.get("Text") or (
            "Velký enkodér" if self.key == 12 else "Malý enkodér" if self.key == 13 else f"Tlačítko #{self.key + 1}"
        )
        self.screen_sub.configure(text=f"▶ {cur_name}")

        # Upozornění a zámek dlouhého stisku pro malý enkodér (#13)
        if self.key == 13:
            self.enc13_notice.grid()
            self.long.set_locked(True)
        else:
            self.enc13_notice.grid_remove()
            self.long.set_locked(False)

        # Skrytí / zobrazení polí pro displej podle toho, jestli je vybraný enkodér
        is_encoder = self.key >= 12
        if is_encoder:
            self.lbl_display_name.grid_remove()
            self.f_label.grid_remove()
            self.lbl_db.grid_remove()
            self.colors["dbCol"].grid_remove()
            self.lbl_dt.grid_remove()
            self.colors["dtCol"].grid_remove()
            self.lbl_char_warn.grid_remove()
        else:
            self.lbl_display_name.grid()
            self.f_label.grid()
            self.lbl_db.grid()
            self.colors["dbCol"].grid()
            self.lbl_dt.grid()
            self.colors["dtCol"].grid()
            self.lbl_char_warn.grid()

        enc_ring_col = bank.get("EncColor")
        for n, w in enumerate(self.buttons):
            b = self.button(n)
            if n < 12:
                col = b.get("dbCol") or b.get("Color") or DEFAULT_BTN_BG
                fg = b.get("dtCol") or (
                    DEFAULT_BTN_FG if ("dbCol" not in b and "Color" not in b)
                    else ((17, 24, 39) if sum(col) > 380 else (249, 250, 251))
                )
            else:
                col = b.get("Color") or (210, 214, 220)
                fg = (17, 24, 39) if sum(col) > 380 else (249, 250, 251)

            hx = hexcol(col)
            selected = n == self.key
            if isinstance(w, RoundEncoder):
                w.draw(hx, hexcol(fg), selected, enc_ring_col if n == 12 else None)
            else:
                raw_title = b.get("Text") or f"#{n + 1}"
                overflow = len(raw_title) > MAX_DISPLAY_CHARS
                title = raw_title[:MAX_DISPLAY_CHARS] + "…" if overflow else raw_title
                border_col = (
                    "#ef4444" if selected else ("#f59e0b" if overflow else "#4b5563")
                )
                w.configure(
                    text=title,
                    width=74,
                    height=58,
                    fg_color=hx,
                    hover_color=hx,
                    text_color=hexcol(fg),
                    border_width=4 if selected else 2,
                    border_color=border_col,
                )
                

        self.label.set(cur_b.get("Text", ""))
        self.main.set(cur_b.get("Down", cur_b.get("Ctrl", cur_b.get("Short"))))
        self.long.set(cur_b.get("Long"))
        for k, c in self.colors.items():
            c.set(cur_b.get(k))
        self.key_snap = self.key_state()

    # ----- akce
    def pick_key(self, n):
        if self.commit():
            self.key = n
            self.show_key()

    def pick_bank_idx(self, target):
        if target == self.bank:
            return
        if self.commit():
            self.bank = target
            self.show_bank()

    def new_bank(self):
        if self.commit():
            self.map.append({"Name": "Nová banka", "Buttons": [], "Encoders": []})
            self.bank = len(self.map) - 1
            self.show_bank()

    def copy_bank(self):
        if self.commit():
            new = copy.deepcopy(self.map[self.bank])
            new["Name"] = new.get("Name", "Banka") + " kopie"
            self.map.insert(self.bank + 1, new)
            self.bank += 1
            self.show_bank()

    def del_bank(self):
        if len(self.map) > 1 and messagebox.askyesno("Smazat", "Opravdu smazat banku?"):
            del self.map[self.bank]
            self.bank = min(self.bank, len(self.map) - 1)
            self.show_bank()

    def move_bank(self, step):
        j = self.bank + step
        if 0 <= j < len(self.map) and self.commit():
            self.map[self.bank], self.map[j] = self.map[j], self.map[self.bank]
            self.bank = j
            self.show_bank()

    def load_source(self, source):
        head, keymap, tail = parse(source)
        if not keymap:
            raise ValueError("KeyMap je prázdná.")
        self.head, self.map, self.tail = head, keymap, tail
        self.saved = copy.deepcopy(keymap)
        self.bank = self.key = 0
        self.is_fresh = False
        self.show_bank()

    def discard_ok(self):
        if not self.commit():
            return False
        return self.map == self.saved or messagebox.askyesno(
            "Neuložené změny", "Zahodit neuložené změny?"
        )

    def open_file(self):
        if not self.discard_ok():
            return
        p = filedialog.askopenfilename(filetypes=[("Python", "*.py")])
        if p:
            try:
                self.load_source(Path(p).read_text(encoding="utf-8"))
                self.path = Path(p)
            except (OSError, ValueError, SyntaxError) as err:
                messagebox.showerror("Nelze načíst", str(err))

    def save_file(self, ask=False):
        if not self.commit():
            return
        path = self.path
        if ask or path is None:
            p = filedialog.asksaveasfilename(
                initialfile="KeySettings.py", defaultextension=".py"
            )
            if not p:
                return
            path = Path(p)
        try:
            if path.exists():
                shutil.copy(path, f"{path}.bak")
            path.write_text(dump(self.head, self.map, self.tail), encoding="utf-8")
        except OSError as err:
            messagebox.showerror("Nelze uložit", str(err))
            return
        self.path = path
        self.saved = copy.deepcopy(self.map)

    def load_pad(self):
        if not self.discard_ok():
            return
        try:
            port = find_port()
            if not port:
                return
            with Pad(port) as pad:
                source = pad.read()
            self.load_source(source)
            self.path = None
            messagebox.showinfo("Hotovo", "Konfigurace načtena z padu.")
        except Exception as err:
            messagebox.showerror("Nepovedlo se", str(err))

    def _is_map_empty(self):
        """Vrátí True, pokud v žádném tlačítku ani enkodéru není nic nastaveno."""
        for bank in self.map:
            for b in bank.get("Buttons", []):
                if any(b.get(k) for k in ("Down", "Ctrl", "Short", "Long", "Text")):
                    return False
            for enc in bank.get("Encoders", []):
                for d in enc:
                    if d:
                        return False
        return True

    def send_pad(self):
        if not self.commit():
            return

        if self.is_fresh or self._is_map_empty():
            ok = messagebox.askyesno(
                "Pozor – prázdný profil!",
                "V editoru ještě nemáš načtená žádná data z padu ani ze souboru "
                "(nebo je profil úplně prázdný).\n\n"
                "Nahráním PŘEPÍŠEŠ a smažeš stávající konfiguraci v MacroPadu!\n\n"
                "Opravdu chceš pokračovat?",
                icon="warning",
                default="no",
            )
            if not ok:
                return

        try:
            port = find_port()
            if not port:
                return
            text = dump(self.head, self.map, self.tail)
            with Pad(port) as pad:
                pad.write(text)
            self.saved = copy.deepcopy(self.map)
            self.is_fresh = False
            messagebox.showinfo("Hotovo", "Nahráno, pad se restartuje.")
        except Exception as err:
            msg = str(err)
            if "Cannot remount '/'" in msg or "read-only" in msg.lower():
                if messagebox.askyesno(
                    "MacroPad je připojený jako USB disk",
                    "Tvůj MacroPad má v boot.py zapnutý USB disk CIRCUITPY, "
                    "takže do něj editor nemůže zapisovat přímo přes sériový port.\n\n"
                    "Chceš místo toho uložit soubor KeySettings.py ručně na disk CIRCUITPY?",
                    icon="info",
                ):
                    self.save_file(ask=True)
            else:
                messagebox.showerror("Nepovedlo se", msg)

    def quit_app(self):
        if self.discard_ok():
            self.destroy()
            
    def _update_label_check(self):
        if self.key >= 12:
            return
        text = self.label.get()
        n = len(text)
        if n > MAX_DISPLAY_CHARS:
            self.lbl_char_warn.configure(
                text=f"⚠ Přesahuje displej ({n}/{MAX_DISPLAY_CHARS} znaků)",
                text_color="#f59e0b",
            )
        else:
            self.lbl_char_warn.configure(
                text=f"{n}/{MAX_DISPLAY_CHARS} znaků",
                text_color="#9ca3af",
            )
        # Živý náhled zkráceného textu přímo na vybraném tlačítku
        btn_widget = self.buttons[self.key]
        if not isinstance(btn_widget, RoundEncoder):
            display_text = text if text else f"#{self.key + 1}"
            if len(display_text) > MAX_DISPLAY_CHARS:
                display_text = display_text[:MAX_DISPLAY_CHARS] + "…"
            btn_widget.configure(text=display_text)


if __name__ == "__main__":
    App().mainloop()