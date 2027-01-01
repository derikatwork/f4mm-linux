# DBA review — WI-001 baseline review of main 9727b69

**Reviewer:** Database Architect & Administrator (acting role). **Scope:** `bethmm/manifest.py` (schema v3) and every SQL statement in `bethmm/`.

**Evidence:**
- `grep -n "execute(" bethmm/*.py`: every statement reviewed;
- EXPLAIN QUERY PLAN of the key queries;
- a growth measurement with the real CLI: `.venv/bin/python -I .shop/work/WI-001-shop-bootstrap/evidence/journal_growth.py 2000`.

## Summary

The engine is SQLite, a single file per user with no server. That is the right choice for a single-user desktop app. The schema is small and mostly sound:
- every value is bound with `?`;
- the few identifiers put into SQL text (`ALTER TABLE … ADD COLUMN {column}`, `UPDATE mods SET {…}`, `SELECT 1 FROM {table}`) come only from fixed literals in the code, never from input;
- timestamps are UTC ISO 8601 (`datetime.now(timezone.utc)`);
- `PRAGMA foreign_keys = ON` is set on every connection;
- writes happen under an exclusive `flock` and in transactions;
- WAL with `synchronous = NORMAL` is chosen deliberately, and the trade-off is documented in `_fast_commits`;
- read-only views open the file `mode=ro` and upgrade an older schema in memory, so a dry run never writes;
- a newer schema is refused and left untouched, with a test (`test_newer_schema_is_refused_and_left_untouched`);
- the v1 → v3 upgrade has a test (`test_schema_1_is_upgraded`);
- `PRAGMA integrity_check` on a manifest after install and three purge/deploy cycles gives `ok`.

**3 findings:** Medium 1 · Low 2. All are pre-existing.

## Query plans (synthetic manifest: one mod of 2000 files, fallout4)

| Query | Plan |
| --- | --- |
| mods of a game, in order | SEARCH mods USING INDEX mods_by_game (game_id=?) |
| files of a mod | SEARCH mod_files USING INDEX sqlite_autoindex_mod_files_1 (mod_id=?) |
| deployed files of a game | SEARCH deployed USING INDEX sqlite_autoindex_deployed_1 (game_id=?) |
| unfinished journal entries | SEARCH journal USING INDEX journal_unfinished (status=?) |
| deployed rows of a mod (uninstall check) | SCAN deployed (see nit 1) |
| history of a game | SCAN journal, newest first, stopping at the LIMIT |

## Findings

### DBA-1: [Recovery] The manifest is never backed up, not even before a schema upgrade
- **Severity:** Medium
- **Route to:** DBA
- **Stage of origin:** 1 Design
- **Build:** 9727b69
- **What:** `manifest.db` is the only record of which files in the game folder the app created. The README's promise that "the game folder can always go back to exactly how it was" depends on it.
  - Nothing copies it: the only `.backup(` call is `manifest.py:331`, which copies the file *into memory* for a dry run.
  - `_migrate` upgrades the file in place with no copy taken first. After an upgrade, an older app refuses the file ("written by a newer version of the app"), and there is no copy of the old file to go back to.
- **Impact:**
  - If the file is lost or damaged (a disk error, a deleted `~/.local/share`, a bad sync tool), the app can no longer tell its links and backups from the user's own files.
  - Purge and repair stop working. Undoing a large modlist by hand is painful, and the hardlink mode leaves nothing to tell links from originals.
- **Evidence:** `grep -rn "\.backup(" bethmm/` → only `bethmm/manifest.py:331: disk.backup(mem)`. `_migrate` (`manifest.py:367-391`) runs `executescript(_SCHEMA)` and `ALTER TABLE` on the live file.
- **Recommended change:**
  - Before any upgrade, and at most once a day before the first change, copy the manifest with the SQLite backup API to `manifest-backups/manifest-<UTC timestamp>.db`. Keep the newest few, for example 5.
  - Write the copy to a temporary name and rename it, so a crash can't leave a half copy.
  - Document how to restore in the README's Troubleshooting section, and test the restore.
- **Status:** Open

### DBA-2: [Growth] The journal grows without limit
- **Severity:** Low
- **Route to:** DBA
- **Stage of origin:** 1 Design
- **Build:** 9727b69
- **What:** Every link and unlink adds a `journal` row, and nothing ever removes one. In contrast, the text log is rotated (`log.py`: 5 MB × 5 files).
- **Evidence:** `.venv/bin/python -I .shop/work/WI-001-shop-bootstrap/evidence/journal_growth.py 2000` (the real CLI, a throwaway home, one mod of 2000 files):
```
after install of 2000 files  journal rows=   2002  db files=  1.44 MB
after purge+deploy #1        journal rows=   6006  db files=  2.40 MB
after purge+deploy #2        journal rows=  10010  db files=  3.38 MB
after purge+deploy #3        journal rows=  14014  db files=  4.34 MB
```
  That is about 2 rows and 0.24 KB per file per purge-and-deploy cycle. A 100,000-file modlist would add about 48 MB per full cycle, for ever.
- **Recommended change:** keep every unfinished (`intent`) entry, because crash recovery needs them. Prune finished entries beyond a cap, for example the newest 50,000 or 180 days, inside the same locked transaction that writes new entries. `history` (newest 50 by default) is unaffected.
- **Status:** Open

### DBA-3: [Constraints] Some rules live only in application code
- **Severity:** Low
- **Route to:** DBA
- **Stage of origin:** 1 Design
- **Build:** 9727b69
- **What:**
  - `deployed.mod_id` has no foreign key to `mods(id)`; `PRAGMA foreign_key_list(deployed)` → `[]`. Only `remove_mod`'s check (`manifest.py:627`) stops a mod with deployed files being deleted.
  - The flag columns (`games.deployed`, `mods.enabled`, `plugins.listed`, `plugins.active`) have no `CHECK (x IN (0, 1))`.
  - The fixed-vocabulary columns (`deployed.link_type`, `journal.status`) have no `CHECK (… IN (…))` either.
- **Impact:** today every write goes through the app's own methods with literal values, so nothing bypasses these rules yet. A future code path, or a hand edit during troubleshooting, could store a value the rest of the code doesn't expect, such as an orphaned deployed row whose mod is gone. The database wouldn't stop it.
- **Recommended change:** schema v4 rebuilds the affected tables with the constraints. That means `CREATE TABLE new … ; INSERT … SELECT … ; DROP ; ALTER TABLE … RENAME`, inside one transaction, after the DBA-1 backup, and after a pre-check that reports any existing rows that would break the new rules instead of failing half-way. Test it forward from v1, v2 and v3 files.
- **Status:** Open

## Nits (not defects)
1. `SELECT 1 FROM deployed WHERE mod_id = ?` scans the table. It runs once per uninstall, and at 100,000 rows a scan takes milliseconds, so no index is needed; each extra index slows every deploy.
2. `plugins.name_key` uses `str.lower()` while paths use `fold_path`. Plugin names are ASCII in practice, but one shared folding function would keep the two consistent.
