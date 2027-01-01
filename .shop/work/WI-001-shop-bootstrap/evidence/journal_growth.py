"""DBA check: how fast the manifest's journal grows with ordinary use."""
import os, sqlite3, sys, tempfile, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[4]  # the clone this script is in
home = Path(tempfile.mkdtemp(prefix="dba-home-", dir=os.environ.get("TMPDIR", "/tmp")))
for v in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "BETHMM_CONFIG_DIR", "BETHMM_DATA_DIR"):
    os.environ.pop(v, None)
os.environ.update(HOME=str(home), USER="player")
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from helpers import make_plugin, make_tree
from bethmm.cli import main as bethmm
prefix = home / "Games" / "fallout-4"
make_tree(prefix, ["system.reg", "user.reg", "drive_c/users/player/AppData/Local/"])
game = prefix / "drive_c" / "GOG Games" / "Fallout 4 GOTY"
make_tree(game, {"Fallout4.exe": b"exe", "goggame-1998527297.info": b"{}", "Data/Fallout4.esm": make_plugin(())})
assert bethmm(["use", "fallout4"]) == 0
N = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
arc = home / "Big Texture Pack-50001-1-0-1700000000.zip"
with zipfile.ZipFile(arc, "w") as z:
    for i in range(N):
        z.writestr(f"textures/pack/t{i:05d}.dds", b"x")
assert bethmm(["install", str(arc), "--yes"]) == 0
db_path = home / ".local/share/beth-mod-manager/manifest.db"
def stats(label):
    db = sqlite3.connect(db_path)
    rows = db.execute("SELECT count(*) FROM journal").fetchone()[0]
    db.close()
    size = sum(p.stat().st_size for p in db_path.parent.glob("manifest.db*"))
    print(f"{label:28s} journal rows={rows:7d}  db files={size/1e6:6.2f} MB")
stats(f"after install of {N} files")
for cycle in range(1, 4):
    assert bethmm(["purge", "--yes"]) == 0
    assert bethmm(["deploy"]) == 0
    stats(f"after purge+deploy #{cycle}")
