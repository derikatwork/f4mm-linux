"""Designer review: the running GUI in its states, keyboard focus, contrast, zoom."""
import os, sys, tempfile, zipfile, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]  # the clone this script is in
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
mode = sys.argv[2] if len(sys.argv) > 2 else "normal"
home = Path(tempfile.mkdtemp(prefix=f"ux-{mode}-", dir=str(OUT.parent)))
for v in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "BETHMM_CONFIG_DIR", "BETHMM_DATA_DIR"):
    os.environ.pop(v, None)
os.environ.update(HOME=str(home), USER="player")
(home / "Downloads").mkdir()
os.chdir(home / "Downloads")
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from PySide6.QtCore import QEventLoop, QTimer, Qt
from PySide6.QtGui import QFont, QPalette, QColor
from PySide6.QtWidgets import QApplication
app = QApplication([]); app.setStyle("Fusion"); app.setFont(QFont("Inter", 10))
from bethmm.cli import main as bethmm
from bethmm.gui.main_window import MainWindow
from bethmm.settings import load_settings
from helpers import make_plugin, make_tree

def wait(ms=300):
    loop = QEventLoop(); QTimer.singleShot(ms, loop.quit); loop.exec()

def plugin(*m): return make_plugin(m or ("Fallout4.esm",), author="demo")

def demo_game():
    prefix = home / "Games" / "fallout-4"
    make_tree(prefix, ["system.reg", "user.reg", "drive_c/users/player/AppData/Local/"])
    root = prefix / "drive_c" / "GOG Games" / "Fallout 4 GOTY"
    make_tree(root, {"Fallout4.exe": b"exe", "goggame-1998527297.info": b"{}", "Data/Fallout4.esm": make_plugin(())})
    assert bethmm(["use", "fallout4"]) == 0
    for name, entries in [
        ("Wasteland Weather-1-1-0-1700000000.zip", {"WastelandWeather.esp": plugin(), "textures/sky/a.dds": b"w"}),
        ("Nuka Park Raiders-2-1-0-1700000000.zip", {"NukaParkRaiders.esp": plugin("Fallout4.esm", "DLCNukaWorld.esm")}),
        ("Quiet Mod-3-1-0-1700000000.zip", {"QuietMod.esp": plugin(), "textures/sky/a.dds": b"q"}),
    ]:
        arc = home / "Downloads" / name
        with zipfile.ZipFile(arc, "w") as z:
            for k, v in entries.items(): z.writestr(k, v)
        assert bethmm(["install", str(arc), "--yes"]) == 0
    assert bethmm(["disable", "Quiet Mod"]) == 0

if mode in ("normal", "zoom", "small", "dark"):
    demo_game()
elif mode == "damaged":
    demo_game()
    db = home / ".local/share/beth-mod-manager/manifest.db"
    for p in db.parent.glob("manifest.db*"):
        p.write_bytes(b"this is not a database" * 100)
# mode "empty": no games at all

if mode == "dark":
    pal = QPalette()
    for role, c in [(QPalette.ColorRole.Window, "#2b2b2b"), (QPalette.ColorRole.Base, "#1e1e1e"),
                    (QPalette.ColorRole.Text, "#e6e6e6"), (QPalette.ColorRole.WindowText, "#e6e6e6"),
                    (QPalette.ColorRole.Button, "#3a3a3a"), (QPalette.ColorRole.ButtonText, "#e6e6e6")]:
        pal.setColor(role, QColor(c))
    app.setPalette(pal)

settings = load_settings()
w = MainWindow(settings)
w.run_dialog = lambda d: True; w.ask = lambda *a, **k: True
told = []
w.tell = lambda *a, **k: told.append((a, k))
size = (900, 560) if mode == "small" else (1280, 800)
w.resize(*size); w.show(); wait(600)
while w.busy: wait(100)
w.grab().save(str(OUT / f"{mode}-mods.png"))
w.lists.setCurrentIndex(1); wait(300)
w.grab().save(str(OUT / f"{mode}-plugins.png"))
w.lists.setCurrentIndex(0); wait(100)

def describe(x):
    name = type(x).__name__
    label = ""
    for attr in ("text", "currentText", "windowTitle", "placeholderText"):
        f = getattr(x, attr, None)
        if callable(f):
            try:
                t = f()
            except Exception:
                t = ""
            if t: label = t; break
    return f"{name}[{x.objectName() or '-'}] acc='{x.accessibleName()}' label='{label[:40]}'"

info = {"mode": mode, "told": [str(a)[:300] for a in told]}
if mode == "normal":
    # focus chain: Tab order through the window
    w.activateWindow(); w.table.setFocus(); wait(100)
    chain, x = [], w.table
    for _ in range(40):
        chain.append(describe(x) + (" [focus:%s]" % x.focusPolicy().name))
        x = x.nextInFocusChain()
        if x is w.table: break
    info["focus_chain"] = chain
    # accessible names of all buttons and inputs
    from PySide6.QtWidgets import QAbstractButton, QLineEdit, QComboBox, QAbstractItemView
    unnamed = []
    for cls in (QAbstractButton, QLineEdit, QComboBox, QAbstractItemView):
        for c in w.findChildren(cls):
            text = c.text() if hasattr(c, "text") and callable(c.text) else ""
            if not c.accessibleName() and not text and c.isVisible():
                unnamed.append(describe(c))
    info["unnamed_visible_controls"] = unnamed
    pal = app.palette()
    def hexc(c): return c.name()
    info["palette"] = {
        "Base": hexc(pal.color(QPalette.ColorRole.Base)),
        "Window": hexc(pal.color(QPalette.ColorRole.Window)),
        "Text": hexc(pal.color(QPalette.ColorRole.Text)),
        "DisabledText": hexc(pal.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text)),
        "Highlight": hexc(pal.color(QPalette.ColorRole.Highlight)),
        "HighlightedText": hexc(pal.color(QPalette.ColorRole.HighlightedText)),
    }
    # keyboard: does Space on a selected mod row toggle it?
    w.table.setFocus(); w.table.selectRow(0); wait(100)
    from PySide6.QtTest import QTest
    before = [r.mod.enabled for r in w.model.rows]
    idx = w.table.currentIndex()
    info["current_index_col"] = idx.column()
    QTest.keyClick(w.table, Qt.Key.Key_Space); wait(600)
    while w.busy: wait(100)
    after = [r.mod.enabled for r in w.model.rows]
    info["space_toggles_enabled"] = before != after
    info["status_after_space"] = w.statusBar().currentMessage()
(OUT / f"{mode}-info.json").write_text(json.dumps(info, indent=1))
print("done", mode)
