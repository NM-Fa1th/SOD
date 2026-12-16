"""Збирає web/index.html з одного скрипта (config + модулі) і розмітки."""
import pathlib, subprocess, sys
here = pathlib.Path(__file__).parent
subprocess.run([sys.executable, str(here / "mkconfig.py")], check=True)
parts = ["config.js"] + sorted(p.name for p in (here / "src").glob("[0-9]*.js"))
code = "\n".join((here / "src" / p).read_text(encoding="utf8") for p in parts)
assert "</script" not in code
html = (here / "template.html").read_text(encoding="utf8").replace("/*BUNDLE*/", code)
(here / "index.html").write_text(html, encoding="utf8")
print("index.html", len(html) // 1024, "KB")
