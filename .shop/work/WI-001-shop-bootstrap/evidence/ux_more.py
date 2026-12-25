import os, sys, tempfile, json
from pathlib import Path
ROOT = Path("/home/user/f4mm-linux"); OUT = Path(sys.argv[1]); mode = sys.argv[2]
home = Path(tempfile.mkdtemp(prefix=f"ux2-{mode}-", dir=str(OUT.parent)))
for v in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "BETHMM_CONFIG_DIR", "BETHMM_DATA_DIR"):
    os.environ.pop(v, None)
os.environ.update(HOME=str(home), USER="player"); (home / "Downloads").mkdir(); os.chdir(home / "Downloads")
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from PySide6.QtCore import QEventLoop, QTimer, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
app = QApplication([]); app.setStyle("Fusion"); app.setFont(QFont("Inter", 10))
from bethmm.cli import main as bethmm
from bethmm.gui.main_window import MainWindow
from bethmm.settings import load_settings
from helpers import make_plugin, make_tree
def wait(ms=300):
    loop = QEventLoop(); QTimer.singleShot(ms, loop.quit); loop.exec()
prefix = home / "Games" / "fallout-4"
make_tree(prefix, ["system.reg", "user.reg", "drive_c/users/player/AppData/Local/"])
root = prefix / "drive_c" / "GOG Games" / "Fallout 4 GOTY"
make_tree(root, {"Fallout4.exe": b"exe", "goggame-1998527297.info": b"{}", "Data/Fallout4.esm": make_plugin(())})
assert bethmm(["use", "fallout4"]) == 0
if mode == "damaged":
    import zipfile
    arc = home / "Downloads" / "A Mod-1-1-0-1700000000.zip"
    with zipfile.ZipFile(arc, "w") as z: z.writestr("AMod.esp", make_plugin(("Fallout4.esm",)))
    assert bethmm(["install", str(arc), "--yes"]) == 0
    db = home / ".local/share/beth-mod-manager/manifest.db"
    for p in db.parent.glob("manifest.db*"): p.write_bytes(b"not a database" * 100)
w = MainWindow(load_settings())
told, asked = [], []
w.run_dialog = lambda d: True
w.ask = lambda *a, **k: (asked.append(str(a)[:300]), True)[1]
w.tell = lambda *a, **k: told.append(str(a)[:400])
w.resize(1280, 800); w.show(); wait(600)
while w.busy: wait(100)
info = {"mode": mode, "status": w.statusBar().currentMessage() or w.state_label.text() if hasattr(w, "state_label") else ""}
info["actions_enabled"] = {n: getattr(w, n).isEnabled() for n in ("act_install", "act_deploy", "act_purge", "act_verify", "act_uninstall")}
if mode == "damaged":
    w.deploy(); wait(800)
    while w.busy: wait(100)
    info["after_deploy_told"] = told[:]; info["asked"] = asked[:]
    info["messages_tail"] = w.findChild(type(w.findChildren(__import__("PySide6.QtWidgets", fromlist=["QPlainTextEdit"]).QPlainTextEdit)[0]) if w.findChildren(__import__("PySide6.QtWidgets", fromlist=["QPlainTextEdit"]).QPlainTextEdit) else object).toPlainText()[-800:] if w.findChildren(__import__("PySide6.QtWidgets", fromlist=["QPlainTextEdit"]).QPlainTextEdit) else "no QPlainTextEdit"
if mode == "nomods":
    w.grab().save(str(OUT / "nomods-mods.png"))
    # real Tab order from the game combo
    w.activateWindow(); w.game_combo.setFocus(); wait(100)
    order = []
    for _ in range(15):
        f = app.focusWidget()
        order.append(f"{type(f).__name__}:{f.accessibleName() or (f.text() if hasattr(f,'text') and callable(f.text) else '')}")
        QTest.keyClick(f, Qt.Key.Key_Tab); wait(50)
    info["tab_order"] = order
(OUT / f"more-{mode}.json").write_text(json.dumps(info, indent=1)); print("done", mode)
