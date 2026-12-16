"""Генерує src/config.js із ../config.py (єдине джерело налаштувань)."""
import json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import config

names = [n for n in dir(config) if n.isupper()]
out = {n: getattr(config, n) for n in names}
txt = json.dumps(out, ensure_ascii=False, indent=1, default=list)
open(os.path.join(os.path.dirname(__file__), "src", "config.js"), "w", encoding="utf-8").write(
    "// Автогенеровано з config.py (python3 web/mkconfig.py). Не редагувати вручну.\nconst CONFIG = " + txt + ";\n")
print("config.js", len(txt))
