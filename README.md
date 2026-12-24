# MacroPad Studio

Grafický editor konfigurace `KeySettings.py` pro MacroPad (CircuitPython) bez nutnosti používat Thonny nebo ručně upravovat kód.

## Možnost 1: Instalátor pro Windows (doporučeno)
1. Otevři sekci **Releases** vpravo a stáhni `MacroPadEditor_Setup.exe`.
2. Spusť instalátor – instalace nevyžaduje administrátorská práva a volitelně vytvoří zástupce na ploše.
   - *Poznámka:* Protože program není placeně digitálně podepsaný, Windows při prvním spuštění **instalátoru** zobrazí modré okno *„Windows chránil váš počítač“*. Stačí kliknout na **Další informace → Přesto spustit**.
3. Po nainstalování se **MacroPad Studio** spouští normálně z plochy nebo z nabídky Start už bez jakéhokoli varování.

## Možnost 2: Spuštění přímo jako Python skript (`.py`)
Pokud nechceš instalovat `.exe` soubor (nebo používáš jiný systém než Windows), můžeš si přímo z tohoto repozitáře stáhnout soubor **`macropad_editor.py`** (ideálně i s **`logo.png`**) a spustit ho přes Python:

1. Nainstaluj potřebné knihovny:
   ```bash
   pip install pyserial customtkinter pillow
