#!/usr/bin/python3
"""Установка калькулятора для текущего пользователя, без sudo. Удаление: install.py --remove"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ID = "io.github.local.Calculator"
SRC = Path(__file__).resolve().parent
DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
APP = DATA / "local-calculator"
DESKTOP = DATA / "applications" / f"{ID}.desktop"
ICON = DATA / "icons/hicolor/scalable/apps" / f"{ID}.svg"
FILES = ("calculator.py", "engine.py")

if "--remove" in sys.argv:
    for path in (*(APP / f for f in FILES), DESKTOP, ICON):
        path.unlink(missing_ok=True)
    shutil.rmtree(APP / "__pycache__", ignore_errors=True)
    if APP.is_dir() and not any(APP.iterdir()):
        APP.rmdir()
    print("Калькулятор удалён.")
else:
    for folder in (APP, DESKTOP.parent, ICON.parent):
        folder.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copy(SRC / name, APP / name)
    shutil.copy(SRC / "icon.svg", ICON)
    DESKTOP.write_text(f"""[Desktop Entry]
Type=Application
Name=Калькулятор
GenericName=Привычная раскладка
Comment=Простые вычисления с памятью и журналом
Exec=/usr/bin/python3 "{APP / 'calculator.py'}"
Icon={ID}
Categories=Utility;Calculator;
Keywords=calculator;calc;калькулятор;счёт;
StartupNotify=true
StartupWMClass={ID}
""")
    print("Готово: «Калькулятор» появится в меню приложений.")

# Если в папке значков уже есть кэш, без обновления система не увидит в ней новый значок.
THEME = DATA / "icons/hicolor"
if (THEME / "icon-theme.cache").exists() and shutil.which("gtk-update-icon-cache"):
    subprocess.run(["gtk-update-icon-cache", "-q", "-f", "-t", str(THEME)], check=False)
if shutil.which("update-desktop-database"):
    subprocess.run(["update-desktop-database", str(DESKTOP.parent)], check=False)
