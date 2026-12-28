#!/usr/bin/env python3
"""MacroPad Studio v2.0 – Moderní editor KeySettings.py pro MacroPad (CircuitPython).

Spuštění:        python macropad_studio.py
Závislosti:      python -m pip install pyserial customtkinter pillow
"""
import ast
import copy
import json
import math
import shutil
import sys
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, simpledialog

import customtkinter as ctk
from PIL import Image

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

APP_VERSION = "2.0"
BACKUP_DIR = Path.home() / ".macropad_studio_backups"
SETTINGS_FILE = Path.home() / ".macropad_studio_settings.json"


def load_settings():
    try:
        if SETTINGS_FILE.exists():
            return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"saved_colors": [], "last_file": None}


def save_settings(data):
    try:
        SETTINGS_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass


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

PRESETS = {
    "Kopírovat (Ctrl+C)": (COMBO, "CONTROL+C"),
    "Vložit (Ctrl+V)": (COMBO, "CONTROL+V"),
    "Vyjmout (Ctrl+X)": (COMBO, "CONTROL+X"),
    "Zpět (Ctrl+Z)": (COMBO, "CONTROL+Z"),
    "Alt + Tab": (COMBO, "ALT+TAB"),
    "Snímek obrazovky (Win+Shift+S)": (COMBO, "WINDOWS+SHIFT+S"),
    "Ztlumit mikrofon (Win+Alt+K)": (COMBO, "WINDOWS+ALT+K"),
    "Play / Pause": (MEDIAKEY, "PLAY_PAUSE"),
    "Další skladba": (MEDIAKEY, "SCAN_NEXT_TRACK"),
    "Předchozí skladba": (MEDIAKEY, "SCAN_PREVIOUS_TRACK"),
    "Ztlumit zvuk (Mute)": (MEDIAKEY, "MUTE"),
}

BOOT_MODES = {
    "Postupné zhasínání (původní)": "fade_out",
    "Vlna (scanner)": "wave",
    "Pulsování (dýchání)": "pulse",
    "Duha (rainbow)": "rainbow",
}

BOOT_SPEEDS = {
    "Vypnuto (okamžitý start)": 0.0,
    "Rychlá (0.02 s)": 0.02,
    "Normální (0.07 s – původní)": 0.07,
    "Pomalá (0.15 s)": 0.15,
}

DEFAULT_BTN_BG = (0, 0, 96)       # 0x000060
DEFAULT_BTN_FG = (255, 255, 255)  # 0xFFFFFF
MAX_DISPLAY_CHARS = 7             # XXXXXXX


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
    """Vrátí (head, KeyMap, tail, BootEffect). Soubor se nespouští."""
    source = source.lstrip("\ufeff").replace("\r\n", "\n")
    tree = ast.parse(source)
    lines = source.split("\n")

    boot_effect = None
    keymap_node = None
    boot_node = None

    for node in tree.body:
        if isinstance(node, ast.Assign):
            name = getattr(node.targets[0], "id", "")
            if name == "KeyMap":
                keymap_node = node
            elif name == "BootEffect":
                boot_node = node
                boot_effect = _eval(node.value)

    if keymap_node is None:
        raise ValueError("V souboru není proměnná KeyMap.")

    skip = set()
    if boot_node is not None:
        skip.update(range(boot_node.lineno - 1, boot_node.end_lineno))

    head = "\n".join(lines[i] for i in range(0, keymap_node.lineno - 1) if i not in skip)
    tail = "\n".join(lines[i] for i in range(keymap_node.end_lineno, len(lines)) if i not in skip)
    return head.rstrip("\n"), _eval(keymap_node.value), tail.lstrip("\n"), boot_effect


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


def dump(head, keymap, tail, boot_effect=None):
    parts = []
    if head.strip():
        parts.append(head.rstrip("\n"))
    if boot_effect is not None:
        parts.append("BootEffect = " + _fmt(boot_effect))
    parts.append("KeyMap = " + _fmt(keymap))
    if tail.strip():
        parts.append(tail.rstrip("\n"))
    return "\n\n".join(parts) + "\n"


def _boot_anim_block():
    return (
        "        _d = getattr(self, '_boot_delay', 0.07)\n"
        "        _m = getattr(self, '_boot_mode', 'fade_out')\n"
        "        _c = getattr(self, '_boot_col', (200, 0, 0))\n"
        "        if _d > 0:\n"
        "            if _m == 'wave':\n"
        "                self.LEDs.fill((0, 0, 0))\n"
        "                for i in list(range(20)) + list(range(18, -1, -1)):\n"
        "                    self.LEDs.fill((0, 0, 0))\n"
        "                    self.LEDs[i] = _c\n"
        "                    self.LEDs.show()\n"
        "                    time.sleep(_d * 0.5)\n"
        "                self.LEDs.fill((0, 0, 0))\n"
        "                self.LEDs.show()\n"
        "            elif _m == 'pulse':\n"
        "                for step in list(range(0, 11)) + list(range(9, -1, -1)):\n"
        "                    f = step / 10.0\n"
        "                    self.LEDs.fill((int(_c[0] * f), int(_c[1] * f), int(_c[2] * f)))\n"
        "                    self.LEDs.show()\n"
        "                    time.sleep(_d)\n"
        "            elif _m == 'rainbow':\n"
        "                def _wheel(p):\n"
        "                    p = p & 255\n"
        "                    if p < 85: return (255 - p * 3, p * 3, 0)\n"
        "                    if p < 170: p -= 85; return (0, 255 - p * 3, p * 3)\n"
        "                    p -= 170; return (p * 3, 0, 255 - p * 3)\n"
        "                for j in range(0, 256, 8):\n"
        "                    for i in range(20):\n"
        "                        self.LEDs[i] = _wheel((i * 12 + j) & 255)\n"
        "                    self.LEDs.show()\n"
        "                    time.sleep(_d * 0.5)\n"
        "                self.LEDs.fill((0, 0, 0))\n"
        "                self.LEDs.show()\n"
        "            else:\n"
        "                self.LEDs.fill(_c)\n"
        "                self.LEDs.show()\n"
        "                for i in range(19, -1, -1):\n"
        "                    self.LEDs[i] = (0, 0, 0)\n"
        "                    self.LEDs.show()\n"
        "                    time.sleep(_d)"
    )


def patch_bsp_source(src):
    """Bezpečně doplní podporu BootEffect (včetně Mode) do MacroPad_BSP.py."""
    norm = src.replace("\r\n", "\n")

    if "_boot_mode" in norm:
        return norm, False

    if "BootEffect" in norm and "self._boot_delay = 0.07" in norm:
        old_init = "        self._boot_delay = 0.07\n        _boot_col = (200, 0, 0)"
        new_init = (
            "        self._boot_delay = 0.07\n"
            "        self._boot_mode = 'fade_out'\n"
            "        self._boot_col = (200, 0, 0)\n"
            "        _boot_col = (200, 0, 0)"
        )
        norm = norm.replace(old_init, new_init, 1)
        norm = norm.replace(
            "                _boot_col = _eff.get('Color', _boot_col)",
            "                _boot_col = _eff.get('Color', _boot_col)\n"
            "                self._boot_col = _boot_col\n"
            "                self._boot_mode = _eff.get('Mode', self._boot_mode)",
            1,
        )
        old_loop_v1 = (
            "        if getattr(self, '_boot_delay', 0.07) > 0:\n"
            "            for i in range(19, -1, -1):\n"
            "                self.LEDs[i] = (0, 0, 0)\n"
            "                self.LEDs.show()\n"
            "                time.sleep(self._boot_delay)"
        )
        if old_loop_v1 in norm:
            norm = norm.replace(old_loop_v1, _boot_anim_block(), 1)
            return norm, True

    old_fill = "self.LEDs.fill( (200, 0, 0) )"
    new_fill = (
        "self._boot_delay = 0.07\n"
        "        self._boot_mode = 'fade_out'\n"
        "        self._boot_col = (200, 0, 0)\n"
        "        try:\n"
        "            import KeySettings as _ks\n"
        "            _eff = getattr(_ks, 'BootEffect', None)\n"
        "            if isinstance(_eff, dict):\n"
        "                self._boot_col = _eff.get('Color', self._boot_col)\n"
        "                self._boot_delay = float(_eff.get('Delay', self._boot_delay))\n"
        "                self._boot_mode = _eff.get('Mode', self._boot_mode)\n"
        "        except Exception:\n"
        "            pass\n"
        "        self.LEDs.fill(self._boot_col if (self._boot_delay > 0 and self._boot_mode == 'fade_out') else (0, 0, 0))"
    )
    if old_fill not in norm:
        raise ValueError("V MacroPad_BSP.py se nepodařilo najít řádek pro inicializaci LEDek.")

    norm = norm.replace(old_fill, new_fill, 1)

    old_loop = (
        "        for i in range(19, -1, -1):\n"
        "            self.LEDs[i] = (0, 0, 0)\n"
        "            self.LEDs.show()\n"
        "            time.sleep(0.07)"
    )
    if old_loop not in norm:
        raise ValueError("V MacroPad_BSP.py se nepodařilo najít smyčku startovací animace.")

    norm = norm.replace(old_loop, _boot_anim_block(), 1)
    return norm, True


def _to_jsonable(v):
    if isinstance(v, Sym):
        return {"__sym__": str(v)}
    if isinstance(v, tuple):
        return {"__tuple__": [_to_jsonable(x) for x in v]}
    if isinstance(v, list):
        return [_to_jsonable(x) for x in v]
    if isinstance(v, dict):
        return {k: _to_jsonable(x) for k, x in v.items()}
    return v


def _from_jsonable(v):
    if isinstance(v, dict):
        if "__sym__" in v and len(v) == 1:
            return Sym(v["__sym__"])
        if "__tuple__" in v and len(v) == 1:
            return tuple(_from_jsonable(x) for x in v["__tuple__"])
        return {k: _from_jsonable(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_from_jsonable(x) for x in v]
    return v


def _key(name):
    name = name.strip().upper()
    if name not in KEYS:
        raise ValueError(f"Neznámá klávesa: {name}")
    return Sym("Keycode." + name)


def decode(kind, text):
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

    def _until(self, mark, timeout=10):
        data, end = b"", time.time() + timeout
        while not data.endswith(mark):
            data += self.s.read(1)
            if time.time() > end:
                raise IOError("Pad neodpovídá. Není otevřený v Thonny?")
        return data[: -len(mark)]

    def __enter__(self):
        self.s.write(b"\r\x03\x03")
        time.sleep(0.5)
        self.s.reset_input_buffer()
        self.s.write(b"\r\x01")
        self._until(b"raw REPL; CTRL-B to exit\r\n>")
        return self

    def __exit__(self, *exc):
        try:
            self.s.write(b"\x02")
            time.sleep(0.2)
            self.s.write(b"\x04")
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

    def list_root_files(self):
        raw = self.run("import os\nprint('\\n'.join(os.listdir('/')))")
        return [x.strip() for x in raw.splitlines() if x.strip()]

    def read_file(self, path):
        return self.run(f"print(open({path!r}).read(), end='')").replace("\r\n", "\n")

    def read(self):
        return self.read_file("/KeySettings.py")

    def write_file(self, path, text, bak_path=None):
        data = text.encode()
        tmp = path + ".new"
        self.run(
            f"import os, storage\ntry:\n f=open({tmp!r},'wb')\n"
            f"except OSError:\n storage.remount('/', False)\n f=open({tmp!r},'wb')"
        )
        for i in range(0, len(data), 256):
            self.run(f"f.write({data[i:i + 256]!r})")
        self.run("f.close()")
        if int(self.run(f"print(os.stat({tmp!r})[6])")) != len(data):
            raise IOError(f"Soubor {path} se nepřenesl celý, původní zůstal beze změny.")
        if bak_path:
            self.run(
                f"try:\n os.remove({bak_path!r})\nexcept OSError:\n pass\n"
                f"try:\n os.rename({path!r},{bak_path!r})\nexcept OSError:\n pass\n"
                f"os.rename({tmp!r},{path!r})"
            )
        else:
            self.run(
                f"try:\n os.remove({path!r})\nexcept OSError:\n pass\n"
                f"os.rename({tmp!r},{path!r})"
            )

    def write(self, text):
        self.write_file("/KeySettings.py", text, "/KeySettings.bak")


def detect_ports():
    try:
        from serial.tools import list_ports
        ports = list(list_ports.comports())
        return [p.device for p in ports if p.vid in (0x239A, 0x2E8A)], ports
    except ImportError:
        return [], []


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
        if self.dot:
            r = max(5, (self.size - 2 * pad) // 10)
            dx, dy = cx, self.size - pad - r - 6
            self.create_oval(
                dx - r, dy - r, dx + r, dy + r,
                fill="#dc2626", outline="#991b1b", width=1,
            )


class ColorPickerDialog(ctk.CTkToplevel):
    """Výběr barvy s trvalou paletou uložených barev."""

    def __init__(self, master, initial_rgb):
        super().__init__(master)
        self.title("Výběr barvy")
        self.geometry("360x260")
        self.resizable(False, False)
        self.transient(master)
        self.grab_set()
        self.result = None

        self.settings = load_settings()
        self.saved_colors = [tuple(c) for c in self.settings.get("saved_colors", [])]
        self.cur = list(initial_rgb or (59, 130, 246))

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(12, 6))

        self.preview = ctk.CTkLabel(top, text="", width=64, height=44, corner_radius=8)
        self.preview.pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            top, text="Systémový výběr…", width=130, height=32,
            fg_color="#2a2f3a", hover_color="#383f4e", command=self._system_pick,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            top, text="+ Uložit barvu", width=105, height=32,
            fg_color="#059669", hover_color="#047857", command=self._save_current,
        ).pack(side="right")

        ctk.CTkLabel(
            self, text="Uložené barvy (kliknutím vybereš):",
            font=ctk.CTkFont(size=12), text_color="#9ca3af",
        ).pack(anchor="w", padx=14, pady=(6, 4))

        self.palette_frame = ctk.CTkFrame(self, fg_color="#1c1f26", corner_radius=8, height=96)
        self.palette_frame.pack(fill="x", padx=14, pady=(0, 10))
        self.palette_frame.pack_propagate(False)

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=14, pady=(0, 12))
        ctk.CTkButton(
            btns, text="Zrušit", width=90, fg_color="#374151", hover_color="#4b5563",
            command=self.destroy,
        ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            btns, text="Použít", width=100, fg_color="#2563eb", hover_color="#1d4ed8",
            command=self._confirm,
        ).pack(side="right")

        self._update_preview()
        self._render_palette()

    def _update_preview(self):
        self.preview.configure(fg_color=hexcol(self.cur))

    def _render_palette(self):
        for w in self.palette_frame.winfo_children():
            w.destroy()
        if not self.saved_colors:
            ctk.CTkLabel(
                self.palette_frame, text="Zatím žádné uložené barvy.",
                text_color="#6b7280", font=ctk.CTkFont(size=11),
            ).pack(pady=34)
            return
        for i, col in enumerate(self.saved_colors[:16]):
            b = ctk.CTkButton(
                self.palette_frame, text="", width=34, height=34, corner_radius=6,
                fg_color=hexcol(col), hover_color=hexcol(col),
                border_width=1, border_color="#4b5563",
                command=lambda c=col: self._pick_saved(c),
            )
            b.grid(row=i // 8, column=i % 8, padx=4, pady=6)

    def _pick_saved(self, col):
        self.cur = list(col)
        self._update_preview()

    def _system_pick(self):
        rgb, _ = colorchooser.askcolor(parent=self, initialcolor=hexcol(self.cur))
        if rgb:
            self.cur = [int(x) for x in rgb]
            self._update_preview()

    def _save_current(self):
        c = tuple(self.cur)
        if c not in self.saved_colors:
            self.saved_colors.insert(0, c)
            self.saved_colors = self.saved_colors[:16]
            self.settings["saved_colors"] = [list(x) for x in self.saved_colors]
            save_settings(self.settings)
            self._render_palette()

    def _confirm(self):
        self.result = tuple(self.cur)
        self.destroy()


class ColorPick(ctk.CTkFrame):
    def __init__(self, master, on_change=None, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.value = None
        self.on_change = on_change
        self.btn = ctk.CTkButton(
            self, width=110, height=30, corner_radius=8,
            command=self.pick, font=ctk.CTkFont(size=12, weight="bold"),
        )
        self.btn.pack(side="left", padx=(0, 6))
        self.reset_btn = ctk.CTkButton(
            self, text="✕", width=30, height=30, corner_radius=8,
            fg_color="#333742", hover_color="#4b5263",
            command=lambda: self.set(None, notify=True),
        )
        self.reset_btn.pack(side="left")
        self.set(None)

    def set(self, value, notify=False):
        self.value = value
        if value is None:
            self.btn.configure(
                text="výchozí", fg_color="#2b2f38",
                hover_color="#3a404c", text_color="#d1d5db",
            )
        else:
            light = sum(value) > 380
            hx = hexcol(value)
            self.btn.configure(
                text="%d, %d, %d" % value, fg_color=hx, hover_color=hx,
                text_color="#111111" if light else "#ffffff",
            )
        if notify and self.on_change:
            self.on_change(value)

    def pick(self):
        dlg = ColorPickerDialog(self.winfo_toplevel(), self.value)
        self.wait_window(dlg)
        if dlg.result is not None:
            self.set(dlg.result, notify=True)


class ActionEdit(ctk.CTkFrame):
    def __init__(self, master, kinds):
        super().__init__(master, fg_color="transparent")
        self.kind = tk.StringVar(value=NONE)
        self.text = tk.StringVar()
        self.locked = False

        self.box = ctk.CTkOptionMenu(
            self, variable=self.kind, values=kinds,
            width=165, height=32, command=self._on_kind,
        )
        self.box.grid(row=0, column=0, sticky="w")

        self.entry_combo = ctk.CTkComboBox(
            self, variable=self.text, values=MEDIA, width=220, height=32,
            button_color="#434959", button_hover_color="#525a6e",
        )
        self.entry_combo.grid(row=0, column=1, padx=8)

        self.entry_plain = ctk.CTkEntry(
            self, textvariable=self.text, width=220, height=32, corner_radius=6
        )

        self.adder = ctk.CTkOptionMenu(
            self, values=["+ Klávesa"] + KEYS, width=135, height=32,
            fg_color="#333742", button_color="#434959", button_hover_color="#525a6e",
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

    def apply_preset(self, kind, text):
        if self.locked:
            return
        self.kind.set(kind)
        self.text.set(text)
        self.refresh()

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
        self.title(f"MacroPad Studio v{APP_VERSION}")
        ico_file = resource_path("logo.ico")
        if ico_file.exists():
            try:
                self.iconbitmap(str(ico_file))
            except Exception:
                pass
        self.geometry("1120x950")
        self.minsize(1040, 880)
        self.configure(fg_color="#14161b")

        self.head = (
            "from adafruit_hid.keycode import Keycode\n"
            "from adafruit_hid.consumer_control_code import ConsumerControlCode\n"
        )
        self.tail = ""
        self.map = [{"Name": "BASIC", "Buttons": [], "Encoders": []}]
        self.boot_effect = None
        self.path = None
        self.is_fresh = True
        self.bank = 0
        self.key = 0
        self.saved = copy.deepcopy(self.map)
        self.saved_boot = copy.deepcopy(self.boot_effect)
        self.bank_buttons = []
        self.clipboard_btn = None

        self.undo_stack = []
        self.redo_stack = []

        self.build()
        self.show_bank()
        self._load_boot_ui()
        self._bind_shortcuts()
        self._poll_usb()
        self.after(300, self._auto_load_on_startup)
        self.protocol("WM_DELETE_WINDOW", self.quit_app)

    def _auto_load_on_startup(self):
        found, _ = detect_ports()
        if found:
            try:
                with Pad(found[0]) as pad:
                    source = pad.read()
                self.load_source(source)
                self.path = None
                self.status_file.configure(
                    text=f"Automaticky načteno z padu ({found[0]})"
                )
                return
            except Exception:
                pass

        last = load_settings().get("last_file")
        if last and Path(last).exists():
            try:
                self.load_source(Path(last).read_text(encoding="utf-8"))
                self.path = Path(last)
                self._update_status_file()
            except Exception:
                pass

    def _bind_shortcuts(self):
        self.bind("<Control-z>", lambda e: self.undo())
        self.bind("<Control-y>", lambda e: self.redo())
        self.bind("<Control-s>", lambda e: self.save_file())
        self.bind("<Control-c>", self._shortcut_copy)
        self.bind("<Control-v>", self._shortcut_paste)

    def _is_typing(self):
        return isinstance(self.focus_get(), (tk.Entry, ctk.CTkEntry))

    def _shortcut_copy(self, _e):
        if not self._is_typing():
            self.copy_key()

    def _shortcut_paste(self, _e):
        if not self._is_typing():
            self.paste_key()

    def _push_undo(self):
        snap = copy.deepcopy(self.map)
        if not self.undo_stack or self.undo_stack[-1] != snap:
            self.undo_stack.append(snap)
            if len(self.undo_stack) > 50:
                self.undo_stack.pop()
            self.redo_stack.clear()

    def undo(self):
        if not self.undo_stack:
            return
        self.redo_stack.append(copy.deepcopy(self.map))
        self.map = self.undo_stack.pop()
        self.bank = min(self.bank, len(self.map) - 1)
        self.show_bank()

    def redo(self):
        if not self.redo_stack:
            return
        self.undo_stack.append(copy.deepcopy(self.map))
        self.map = self.redo_stack.pop()
        self.bank = min(self.bank, len(self.map) - 1)
        self.show_bank()

    def build(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # ---- Horní lišta ----
        bar = ctk.CTkFrame(self, fg_color="#1c1f26", corner_radius=0, height=66)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        bar.pack_propagate(False)

        logo_file = resource_path("logo.png")
        if logo_file.exists():
            img = ctk.CTkImage(Image.open(logo_file), size=(36, 36))
            ctk.CTkLabel(bar, image=img, text="").pack(side="left", padx=(16, 6), pady=14)
            brand_pad = (2, 18)
        else:
            brand_pad = (18, 18)

        ctk.CTkLabel(
            bar, text=f"MacroPad Studio {APP_VERSION}",
            font=ctk.CTkFont(size=17, weight="bold"), text_color="#f3f4f6",
        ).pack(side="left", padx=brand_pad, pady=14)

        for text, cmd in (
            ("Otevřít", self.open_file),
            ("Uložit", self.save_file),
            ("Uložit jako", lambda: self.save_file(True)),
        ):
            ctk.CTkButton(
                bar, text=text, width=90, height=34,
                fg_color="#2a2f3a", hover_color="#383f4e", command=cmd,
            ).pack(side="left", padx=3, pady=14)

        ctk.CTkButton(
            bar, text="↶", width=36, height=34,
            fg_color="#232730", hover_color="#333947", command=self.undo,
        ).pack(side="left", padx=(8, 2), pady=14)
        ctk.CTkButton(
            bar, text="↷", width=36, height=34,
            fg_color="#232730", hover_color="#333947", command=self.redo,
        ).pack(side="left", padx=2, pady=14)

        ctk.CTkButton(
            bar, text="⬆  Nahrát do padu", width=145, height=34,
            fg_color="#2563eb", hover_color="#1d4ed8",
            font=ctk.CTkFont(weight="bold"), command=self.send_pad,
        ).pack(side="right", padx=(6, 18), pady=14)

        ctk.CTkButton(
            bar, text="⬇  Načíst z padu", width=130, height=34,
            fg_color="#059669", hover_color="#047857",
            font=ctk.CTkFont(weight="bold"), command=self.load_pad,
        ).pack(side="right", padx=4, pady=14)

        ctk.CTkButton(
            bar, text="Zálohovat pad", width=115, height=34,
            fg_color="#374151", hover_color="#4b5563", command=self.backup_full_pad,
        ).pack(side="right", padx=4, pady=14)

        # ---- Levý panel (Banky) ----
        left = ctk.CTkFrame(self, fg_color="#1c1f26", corner_radius=12, width=215)
        left.grid(row=1, column=0, sticky="nsew", padx=(16, 8), pady=16)
        left.grid_propagate(False)

        ctk.CTkLabel(
            left, text="BANKY (VRSTVY)",
            font=ctk.CTkFont(size=11, weight="bold"), text_color="#9ca3af",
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
                b_actions, text=text, height=30,
                fg_color="#2a2f3a", hover_color="#383f4e", command=cmd,
            ).pack(fill="x", pady=2)

        move_row = ctk.CTkFrame(b_actions, fg_color="transparent")
        move_row.pack(fill="x", pady=(4, 0))
        ctk.CTkButton(
            move_row, text="▲ Nahoru", height=28,
            fg_color="#232730", hover_color="#333947",
            command=lambda: self.move_bank(-1),
        ).pack(side="left", expand=True, fill="x", padx=(0, 2))
        ctk.CTkButton(
            move_row, text="▼ Dolů", height=28,
            fg_color="#232730", hover_color="#333947",
            command=lambda: self.move_bank(1),
        ).pack(side="right", expand=True, fill="x", padx=(2, 0))

        exp_row = ctk.CTkFrame(b_actions, fg_color="transparent")
        exp_row.pack(fill="x", pady=(6, 0))
        ctk.CTkButton(
            exp_row, text="Export", height=28,
            fg_color="#1f2937", hover_color="#374151", command=self.export_bank,
        ).pack(side="left", expand=True, fill="x", padx=(0, 2))
        ctk.CTkButton(
            exp_row, text="Import", height=28,
            fg_color="#1f2937", hover_color="#374151", command=self.import_bank,
        ).pack(side="right", expand=True, fill="x", padx=(2, 0))

        # ---- Pravá část ----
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
            header_row, textvariable=self.name, width=210, height=30, corner_radius=8
        ).pack(side="left", padx=(8, 22))

        ctk.CTkLabel(header_row, text="Barva enkodéru:", text_color="#9ca3af").pack(side="left")
        self.enc_color = ColorPick(header_row, on_change=lambda _c: self._refresh_encoder_ring())
        self.enc_color.pack(side="left", padx=8)

        body_frame = ctk.CTkFrame(
            pad_card, fg_color="#1e2128", corner_radius=18,
            border_width=2, border_color="#323743",
        )
        body_frame.pack(padx=18, pady=(4, 16))

        keys_grid = ctk.CTkFrame(body_frame, fg_color="transparent")
        keys_grid.pack(side="left", padx=(18, 12), pady=16)

        self.buttons = [None] * 14
        for n in range(12):
            b = ctk.CTkButton(
                keys_grid, width=74, height=58, corner_radius=10,
                font=ctk.CTkFont(size=11, weight="bold"),
                command=lambda n=n: self.pick_key(n),
            )
            b.grid(row=n % 4, column=n // 4, padx=4, pady=4)
            self.buttons[n] = b

        right_hw = ctk.CTkFrame(body_frame, fg_color="transparent")
        right_hw.pack(side="left", padx=(8, 18), pady=16, fill="y")

        screen_bezel = ctk.CTkFrame(
            right_hw, width=205, height=115, fg_color="#0f1115",
            corner_radius=8, border_width=2, border_color="#2a2f3a",
        )
        screen_bezel.pack(pady=(0, 14))
        screen_bezel.pack_propagate(False)

        self.screen_title = ctk.CTkLabel(
            screen_bezel, text="BASIC",
            font=ctk.CTkFont(size=13, weight="bold"), text_color="#60a5fa",
        )
        self.screen_title.pack(pady=(22, 4))

        self.screen_sub = ctk.CTkLabel(
            screen_bezel, text="Vyber tlačítko...",
            font=ctk.CTkFont(size=11), text_color="#9ca3af",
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

        # ---- Spodní karta ----
        tabs = ctk.CTkTabview(
            right, fg_color="#1c1f26",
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
            text_color="#93c5fd", fg_color="#1e293b", corner_radius=6,
            font=ctk.CTkFont(size=12), anchor="w", padx=10, pady=6,
        )
        self.enc13_notice.grid(row=0, column=0, columnspan=2, sticky="ew", padx=10, pady=(4, 8))
        self.enc13_notice.grid_remove()

        tools_row = ctk.CTkFrame(f, fg_color="transparent")
        tools_row.grid(row=1, column=0, columnspan=2, sticky="w", padx=10, pady=(2, 8))

        self.preset_menu = ctk.CTkOptionMenu(
            tools_row,
            values=["⚡ Rychlý preset..."] + list(PRESETS.keys()),
            width=190, height=28, fg_color="#2a2f3a", button_color="#3a4150",
            command=self._on_preset,
        )
        self.preset_menu.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            tools_row, text="Kopírovat tlačítko", width=125, height=28,
            fg_color="#2a2f3a", hover_color="#383f4e", command=self.copy_key,
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            tools_row, text="Vložit tlačítko", width=110, height=28,
            fg_color="#2a2f3a", hover_color="#383f4e", command=self.paste_key,
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            tools_row, text="Barvy → celá banka", width=135, height=28,
            fg_color="#374151", hover_color="#4b5563", command=self.apply_colors_to_bank,
        ).pack(side="left", padx=(8, 0))

        self.label = tk.StringVar()
        self.f_label = ctk.CTkEntry(f, textvariable=self.label, width=220, height=32, corner_radius=8)
        self.lbl_char_warn = ctk.CTkLabel(
            f, text=f"0/{MAX_DISPLAY_CHARS}", text_color="#9ca3af", font=ctk.CTkFont(size=12)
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

        self.lbl_display_name.grid(row=2, column=0, sticky="w", pady=3, padx=(10, 18))
        self.f_label.grid(row=2, column=1, sticky="w", pady=3)
        self.lbl_char_warn.grid(row=2, column=1, sticky="w", padx=(232, 0), pady=3)

        rows = [
            (3, "Krátký stisk", self.main),
            (4, "Dlouhý stisk (1,5 s)", self.long),
            (5, "LED v klidu", self.colors["Color"]),
            (6, "LED při stisku", self.colors["PColor"]),
        ]
        for r, text, w in rows:
            ctk.CTkLabel(
                f, text=text, text_color="#d1d5db", font=ctk.CTkFont(size=13)
            ).grid(row=r, column=0, sticky="w", pady=3, padx=(10, 18))
            w.grid(row=r, column=1, sticky="w", pady=3)

        self.lbl_db.grid(row=7, column=0, sticky="w", pady=3, padx=(10, 18))
        self.colors["dbCol"].grid(row=7, column=1, sticky="w", pady=3)
        self.lbl_dt.grid(row=8, column=0, sticky="w", pady=3, padx=(10, 18))
        self.colors["dtCol"].grid(row=8, column=1, sticky="w", pady=3)

        e = tabs.add("Enkodéry (otáčení)")
        self.encs = {}
        names = ("Velký doprava", "Velký doleva", "Malý doprava", "Malý doleva")
        for r, text in enumerate(names):
            ctk.CTkLabel(
                e, text=text, text_color="#d1d5db", font=ctk.CTkFont(size=13)
            ).grid(row=r, column=0, sticky="w", pady=6, padx=(10, 18))
            kind, val, mod = tk.StringVar(), tk.StringVar(), tk.StringVar()
            kbox = ctk.CTkOptionMenu(
                e, variable=kind, width=165, height=32,
                values=[NONE, MEDIAKEY, COMBO, WHEEL],
                command=lambda _v, i=r: (self.encs[i][1].set(""), self.enc_refresh(i)),
            )
            vbox = ctk.CTkComboBox(e, variable=val, width=220, height=32, values=[])
            mbox = ctk.CTkOptionMenu(
                e, variable=mod, width=130, height=32,
                values=["", "CONTROL", "SHIFT", "ALT", "WINDOWS"],
            )
            for c, w in enumerate((kbox, vbox, mbox), 1):
                w.grid(row=r, column=c, padx=4, pady=6)
            self.encs[r] = (kind, val, mod, vbox, mbox)

        ctk.CTkLabel(
            e,
            text="U kolečka myši je hodnota počet kroků (např. 1 nebo -1) a vpravo volitelně držená klávesa.\n"
                 "Poznámka: v otevřeném Menu bank slouží otáčení malým enkodérem k výběru vrstvy.",
            text_color="#9ca3af", font=ctk.CTkFont(size=12), justify="left",
        ).grid(row=4, column=0, columnspan=4, sticky="w", padx=10, pady=(12, 4))

        # ---- Záložka Startovací efekt ----
        be = tabs.add("Startovací efekt")
        self.boot_enabled = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            be,
            text="Upravit uvítací animaci LEDek při startu padu",
            variable=self.boot_enabled,
            command=self._on_boot_toggle,
            font=ctk.CTkFont(size=13, weight="bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(12, 10))

        ctk.CTkLabel(
            be, text="Styl animace", text_color="#d1d5db", font=ctk.CTkFont(size=13)
        ).grid(row=1, column=0, sticky="w", padx=12, pady=6)
        self.boot_mode_var = tk.StringVar(value="Postupné zhasínání (původní)")
        self.boot_mode_menu = ctk.CTkOptionMenu(
            be, variable=self.boot_mode_var, values=list(BOOT_MODES.keys()),
            width=240, height=32, command=lambda _v: self._sync_boot_from_ui(),
        )
        self.boot_mode_menu.grid(row=1, column=1, sticky="w", padx=12, pady=6)

        ctk.CTkLabel(
            be, text="Barva animace", text_color="#d1d5db", font=ctk.CTkFont(size=13)
        ).grid(row=2, column=0, sticky="w", padx=12, pady=6)
        self.boot_color_pick = ColorPick(be, on_change=lambda _c: self._sync_boot_from_ui())
        self.boot_color_pick.grid(row=2, column=1, sticky="w", padx=12, pady=6)

        ctk.CTkLabel(
            be, text="Rychlost animace", text_color="#d1d5db", font=ctk.CTkFont(size=13)
        ).grid(row=3, column=0, sticky="w", padx=12, pady=6)
        self.boot_speed_var = tk.StringVar(value="Normální (0.07 s – původní)")
        self.boot_speed_menu = ctk.CTkOptionMenu(
            be, variable=self.boot_speed_var, values=list(BOOT_SPEEDS.keys()),
            width=240, height=32, command=lambda _v: self._sync_boot_from_ui(),
        )
        self.boot_speed_menu.grid(row=3, column=1, sticky="w", padx=12, pady=6)

        ctk.CTkLabel(
            be,
            text="ℹ  U režimu Duha se vybraná barva ignoruje.\n"
                 "Při prvním nahrání vlastního startovacího efektu do padu se aplikace zeptá na jednorázovou\n"
                 "automatickou úpravu MacroPad_BSP.py a předtím udělá zálohu původního souboru (na pad i do PC).",
            text_color="#9ca3af", font=ctk.CTkFont(size=12), justify="left",
        ).grid(row=4, column=0, columnspan=2, sticky="w", padx=12, pady=(12, 6))

        # ---- Status bar ----
        status = ctk.CTkFrame(self, fg_color="#111318", corner_radius=0, height=28)
        status.grid(row=2, column=0, columnspan=2, sticky="ew")
        status.pack_propagate(False)

        self.status_file = ctk.CTkLabel(
            status, text="Nový profil", text_color="#9ca3af", font=ctk.CTkFont(size=11)
        )
        self.status_file.pack(side="left", padx=16)

        ctk.CTkLabel(
            status,
            text="main.py: české Windows rozložení (keycode_win_cz)",
            text_color="#6b7280", font=ctk.CTkFont(size=11),
        ).pack(side="left", padx=12)

        self.status_usb = ctk.CTkLabel(
            status, text="● MacroPad nepřipojen", text_color="#9ca3af", font=ctk.CTkFont(size=11)
        )
        self.status_usb.pack(side="right", padx=16)

    def _load_boot_ui(self):
        if isinstance(self.boot_effect, dict):
            self.boot_enabled.set(True)
            mode_val = self.boot_effect.get("Mode", "fade_out")
            mode_label = next(
                (k for k, v in BOOT_MODES.items() if v == mode_val),
                "Postupné zhasínání (původní)",
            )
            self.boot_mode_var.set(mode_label)
            self.boot_color_pick.set(self.boot_effect.get("Color", (200, 0, 0)))
            delay = float(self.boot_effect.get("Delay", 0.07))
            closest = min(BOOT_SPEEDS.items(), key=lambda kv: abs(kv[1] - delay))[0]
            self.boot_speed_var.set(closest)
        else:
            self.boot_enabled.set(False)
            self.boot_mode_var.set("Postupné zhasínání (původní)")
            self.boot_color_pick.set((200, 0, 0))
            self.boot_speed_var.set("Normální (0.07 s – původní)")
        self._update_status_file()

    def _on_boot_toggle(self):
        if self.boot_enabled.get():
            self._sync_boot_from_ui()
        else:
            self.boot_effect = None
        self._update_status_file()

    def _sync_boot_from_ui(self):
        if not self.boot_enabled.get():
            return
        mode = BOOT_MODES.get(self.boot_mode_var.get(), "fade_out")
        col = self.boot_color_pick.value or (200, 0, 0)
        delay = BOOT_SPEEDS.get(self.boot_speed_var.get(), 0.07)
        self.boot_effect = {"Mode": mode, "Color": col, "Delay": delay}
        self._update_status_file()

    def _poll_usb(self):
        found, _ = detect_ports()
        if found:
            self.status_usb.configure(
                text=f"● MacroPad připojen ({found[0]})", text_color="#10b981"
            )
        else:
            self.status_usb.configure(
                text="● MacroPad nepřipojen", text_color="#6b7280"
            )
        self._update_status_file()
        self.after(2500, self._poll_usb)

    def _update_status_file(self):
        dirty = " *" if (self.map != self.saved or self.boot_effect != self.saved_boot) else ""
        fname = self.path.name if self.path else "Bez názvu"
        self.status_file.configure(text=f"Soubor: {fname}{dirty}")

    def _on_preset(self, choice):
        if choice in PRESETS:
            k, t = PRESETS[choice]
            self.main.apply_preset(k, t)
        self.preset_menu.set("⚡ Rychlý preset...")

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

    def copy_key(self):
        if not self.commit():
            return
        self.clipboard_btn = copy.deepcopy(self.button(self.key))
        self.screen_sub.configure(text="📋 Tlačítko zkopírováno")

    def paste_key(self):
        if self.clipboard_btn is None:
            messagebox.showinfo("Schránka je prázdná", "Nejdřív nějaké tlačítko zkopíruj (Ctrl+C).")
            return
        self._push_undo()
        bank = self.map[self.bank]
        lst = bank.setdefault("Buttons", [])
        while len(lst) <= self.key:
            lst.append({})
        lst[self.key] = copy.deepcopy(self.clipboard_btn)
        self.show_bank()

    def apply_colors_to_bank(self):
        if not self.commit():
            return
        src = self.button(self.key)
        color_keys = ("Color", "PColor", "dbCol", "dtCol")
        if not any(k in src for k in color_keys):
            messagebox.showinfo("Žádné barvy", "Vybrané tlačítko nemá nastavenou žádnou barvu.")
            return
        self._push_undo()
        bank = self.map[self.bank]
        lst = bank.setdefault("Buttons", [])
        while len(lst) < 12:
            lst.append({})
        for n in range(12):
            for k in color_keys:
                if k in src:
                    lst[n][k] = src[k]
                else:
                    lst[n].pop(k, None)
        self.show_bank()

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

        changed = (
            key_new is not None
            or enc_new is not None
            or self.name.get() != bank.get("Name", "")
            or self.enc_color.value != bank.get("EncColor")
        )
        if changed:
            self._push_undo()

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
                text=title, anchor="w", height=34, corner_radius=8,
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
        self._update_status_file()

    def show_key(self):
        bank = self.map[self.bank]
        self.screen_title.configure(text=bank.get("Name") or f"Banka {self.bank + 1}")
        cur_b = self.button(self.key)
        cur_name = cur_b.get("Text") or (
            "Velký enkodér" if self.key == 12 else "Malý enkodér" if self.key == 13 else f"Tlačítko #{self.key + 1}"
        )
        self.screen_sub.configure(text=f"▶ {cur_name}")

        if self.key == 13:
            self.enc13_notice.grid()
            self.long.set_locked(True)
        else:
            self.enc13_notice.grid_remove()
            self.long.set_locked(False)

        is_encoder = self.key >= 12
        if is_encoder:
            self.lbl_display_name.grid_remove()
            self.f_label.grid_remove()
            self.lbl_char_warn.grid_remove()
            self.lbl_db.grid_remove()
            self.colors["dbCol"].grid_remove()
            self.lbl_dt.grid_remove()
            self.colors["dtCol"].grid_remove()
        else:
            self.lbl_display_name.grid()
            self.f_label.grid()
            self.lbl_char_warn.grid()
            self.lbl_db.grid()
            self.colors["dbCol"].grid()
            self.lbl_dt.grid()
            self.colors["dtCol"].grid()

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
                    text=title, width=74, height=58,
                    fg_color=hx, hover_color=hx, text_color=hexcol(fg),
                    border_width=4 if selected else 2, border_color=border_col,
                )

        self.label.set(cur_b.get("Text", ""))
        self.main.set(cur_b.get("Down", cur_b.get("Ctrl", cur_b.get("Short"))))
        self.long.set(cur_b.get("Long"))
        for k, c in self.colors.items():
            c.set(cur_b.get(k))
        self.key_snap = self.key_state()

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
                text=f"{n}/{MAX_DISPLAY_CHARS} znaků", text_color="#9ca3af",
            )
        btn_widget = self.buttons[self.key]
        if not isinstance(btn_widget, RoundEncoder):
            display_text = text if text else f"#{self.key + 1}"
            if len(display_text) > MAX_DISPLAY_CHARS:
                display_text = display_text[:MAX_DISPLAY_CHARS] + "…"
            btn_widget.configure(text=display_text)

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
            self._push_undo()
            self.map.append({"Name": "Nová banka", "Buttons": [], "Encoders": []})
            self.bank = len(self.map) - 1
            self.show_bank()

    def copy_bank(self):
        if self.commit():
            self._push_undo()
            new = copy.deepcopy(self.map[self.bank])
            new["Name"] = new.get("Name", "Banka") + " kopie"
            self.map.insert(self.bank + 1, new)
            self.bank += 1
            self.show_bank()

    def del_bank(self):
        if len(self.map) > 1 and messagebox.askyesno("Smazat", "Opravdu smazat banku?"):
            self._push_undo()
            del self.map[self.bank]
            self.bank = min(self.bank, len(self.map) - 1)
            self.show_bank()

    def move_bank(self, step):
        j = self.bank + step
        if 0 <= j < len(self.map) and self.commit():
            self._push_undo()
            self.map[self.bank], self.map[j] = self.map[j], self.map[self.bank]
            self.bank = j
            self.show_bank()

    def export_bank(self):
        if not self.commit():
            return
        bank = self.map[self.bank]
        safe = "".join(c for c in bank.get("Name", "banka") if c.isalnum() or c in "-_")
        p = filedialog.asksaveasfilename(
            initialfile=f"{safe or 'banka'}.json",
            defaultextension=".json",
            filetypes=[("MacroPad banka", "*.json")],
        )
        if not p:
            return
        Path(p).write_text(
            json.dumps(_to_jsonable(bank), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        messagebox.showinfo("Exportováno", f"Banka uložena do:\n{p}")

    def import_bank(self):
        if not self.commit():
            return
        p = filedialog.askopenfilename(filetypes=[("MacroPad banka", "*.json")])
        if not p:
            return
        try:
            data = _from_jsonable(json.loads(Path(p).read_text(encoding="utf-8")))
            if not isinstance(data, dict) or "Buttons" not in data:
                raise ValueError("Soubor neobsahuje platnou banku.")
            self._push_undo()
            self.map.append(data)
            self.bank = len(self.map) - 1
            self.show_bank()
        except Exception as err:
            messagebox.showerror("Nelze importovat", str(err))

    def _save_local_backup(self, filename, text):
        try:
            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            (BACKUP_DIR / f"{ts}_{filename}").write_text(text, encoding="utf-8")
            files = sorted(BACKUP_DIR.glob(f"*_{filename}"))
            for old in files[:-10]:
                old.unlink(missing_ok=True)
        except Exception:
            pass

    def backup_full_pad(self):
        target = filedialog.askdirectory(title="Vyber složku pro uložení zálohy z MacroPadu")
        if not target:
            return
        try:
            port = find_port()
            if not port:
                return
            ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            out_dir = Path(target) / f"MacroPad_Backup_{ts}"
            out_dir.mkdir(parents=True, exist_ok=True)
            saved_count = 0
            with Pad(port) as pad:
                for fname in pad.list_root_files():
                    if fname.endswith((".py", ".txt", ".bak")):
                        content = pad.read_file("/" + fname)
                        (out_dir / fname).write_text(content, encoding="utf-8")
                        saved_count += 1
            messagebox.showinfo(
                "Záloha hotová",
                f"Uloženo {saved_count} textových/Python souborů do:\n{out_dir}",
            )
        except Exception as err:
            messagebox.showerror("Záloha se nepovedla", str(err))

    def load_source(self, source):
        head, keymap, tail, boot_eff = parse(source)
        if not keymap:
            raise ValueError("KeyMap je prázdná.")
        self.head, self.map, self.tail, self.boot_effect = head, keymap, tail, boot_eff
        self.saved = copy.deepcopy(keymap)
        self.saved_boot = copy.deepcopy(boot_eff)
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.bank = self.key = 0
        self.is_fresh = False
        self.show_bank()
        self._load_boot_ui()

    def discard_ok(self):
        if not self.commit():
            return False
        dirty = self.map != self.saved or self.boot_effect != self.saved_boot
        return (not dirty) or messagebox.askyesno("Neuložené změny", "Zahodit neuložené změny?")

    def open_file(self):
        if not self.discard_ok():
            return
        p = filedialog.askopenfilename(filetypes=[("Python", "*.py")])
        if p:
            try:
                self.load_source(Path(p).read_text(encoding="utf-8"))
                self.path = Path(p)
                s = load_settings()
                s["last_file"] = str(self.path)
                save_settings(s)
                self._update_status_file()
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
            path.write_text(
                dump(self.head, self.map, self.tail, self.boot_effect), encoding="utf-8"
            )
        except OSError as err:
            messagebox.showerror("Nelze uložit", str(err))
            return
        self.path = path
        s = load_settings()
        s["last_file"] = str(self.path)
        save_settings(s)
        self.saved = copy.deepcopy(self.map)
        self.saved_boot = copy.deepcopy(self.boot_effect)
        self._update_status_file()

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
            self._update_status_file()
            messagebox.showinfo("Hotovo", "Konfigurace načtena z padu.")
        except Exception as err:
            messagebox.showerror("Nepovedlo se", str(err))

    def _is_map_empty(self):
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
                icon="warning", default="no",
            )
            if not ok:
                return

        try:
            port = find_port()
            if not port:
                return
            text = dump(self.head, self.map, self.tail, self.boot_effect)
            self._save_local_backup("KeySettings.py", text)

            with Pad(port) as pad:
                if self.boot_effect is not None:
                    bsp_src = pad.read_file("/MacroPad_BSP.py")
                    if "_boot_mode" not in bsp_src:
                        ans = messagebox.askyesno(
                            "Jednorázová aktualizace MacroPad_BSP.py",
                            "Pro vlastní startovací animaci LEDek (včetně 4 stylů) je potřeba "
                            "jednorázově aktualizovat soubor MacroPad_BSP.py na tvém MacroPadu.\n\n"
                            "Chceš vytvořit zálohu původního souboru (na pad i do PC) a úpravu provést automaticky?",
                            icon="info",
                        )
                        if ans:
                            self._save_local_backup("MacroPad_BSP.py", bsp_src)
                            patched, _ = patch_bsp_source(bsp_src)
                            pad.write_file("/MacroPad_BSP.py", patched, "/MacroPad_BSP.bak")

                pad.write(text)

            self.saved = copy.deepcopy(self.map)
            self.saved_boot = copy.deepcopy(self.boot_effect)
            self.is_fresh = False
            self._update_status_file()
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


if __name__ == "__main__":
    App().mainloop()