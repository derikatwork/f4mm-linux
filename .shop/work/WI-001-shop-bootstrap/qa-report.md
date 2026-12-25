# QA report — WI-001 baseline review of main 9727b69

## Round 1 — 2026-12-25

**Summary:** Full suite re-run green — **1361 passed, 91% coverage** on Python 3.13; also **1376 passed** on Python 3.11 (the stated minimum). Exploratory testing across 20+ charters found **3 defects** (1 Critical routed privately to Security, 2 Low) plus enhancement ideas. The core promises ("never deletes or modifies files it didn't create", "records everything in its manifest", dry-run changes nothing, "back to vanilla") hold under heavy probing — the one exception is the privately-routed extraction issue. **1 item routed to Security privately.**

### Charters run and what was covered

| Charter | Covered | Result |
|---|---|---|
| Suite + coverage re-run | full pytest, 3.13 and 3.11 | 1361 / 1376 pass, 91% cov |
| README walkthrough (CLI) | games→use→analyze→install→list→conflicts→plugins→disable/enable→update→uninstall→purge→deploy→verify | matches README |
| Install from archives | 7z, zip, rar(bsdtar), wrapper folders, deep nesting, FOMOD (CLI defaults), odd/empty/readme-only archives, `..` traversal | all handled |
| Update/replace detection | same-name unrelated nexus mods kept separate; re-install keys on nexus_id | correct |
| Deploy/purge/repair | conflict order "lowest wins", transitive takeover on uninstall, dry-run writes nothing (all commands), user Data files untouched, deploy after user edit/delete, left-alone tracking + recovery | correct |
| Case-insensitivity | mod `Textures/` → game `textures/`; within-mod case collision (warned); cross-mod case-only conflict = one file | correct |
| plugins.txt | asterisk (FO4/SSE) + plain/date-order (NV); enable/disable/move; implicit masters; ESL; missing-master flag; GOG SSE path; CRLF + comments + user lines preserved | correct |
| Failure paths | disk-full (tmpfs), read-only FS deploy + recovery, missing 7z, damaged/truncated archive, corrupt/truncated manifest DB | all graceful |
| Concurrency lock | change blocked with documented message; reads still work; releases cleanly | correct |
| Boundaries/Unicode | empty/whitespace/300-char/dotfile names; accented names; NFC vs NFD | see QA-2 |
| GUI | empty (no game) state controls disabled + message; main window render; install dialog render; screenshots | states correct |
| Backups | Data + game-root files backed up and restored on purge | correct |
| Warnings/hygiene | ResourceWarnings assessed | test-side (crash sims), not app defects |
| Not run | Wine/Lutris/Flatpak checks (not installed) → `check-links` Wine branches, Flatpak sandbox, live `check-links`; covered by suite with fakes |

**Checks not run (environment):** Wine, Lutris and Flatpak are not installed, so live `check-links` (Wine follows links), the Flatpak-sandbox path, and real game launch could not be exercised; these are covered by `tests/test_winecheck.py` (1132 lines, green) with fakes. GUI "busy" and error-dialog states were spot-checked (empty/main render + control disabling) and otherwise rely on `tests/test_gui.py` (green); a full keyboard-only pass was not completed offscreen.

---

### QA-1: [Purge] Purge leaves behind an empty `plugins.txt` (and the AppData dir it created)
- **Severity:** Low
- **Route to:** Developer
- **Stage of origin:** 2 Build
- **Build:** 9727b69
- **Steps to reproduce:**
  1. Fresh home, fake FO4 install where `plugins.txt` does **not** exist yet.
  2. `bethmm install M.zip --yes` (installs a mod; app creates `.../AppData/Local/Fallout4/plugins.txt` with `*A.esp`).
  3. `bethmm purge --yes`
  4. Check `.../AppData/Local/Fallout4/plugins.txt`.
- **Expected:** After purge ("back to vanilla"), the prefix returns to its pre-app state — no `plugins.txt` / `Fallout4` directory that the app itself created where none existed.
- **Actual:** The app-created `Fallout4/` directory remains and `plugins.txt` is left as a 0-byte file (all app lines removed, but the empty file and directory stay).
- **Evidence:**
  ```
  plugins.txt before any mod exists: ABSENT
  after install: EXISTS; content=[*A.esp]
  after purge: EXISTS; size=0
  ```
- **Linked AC:** README "Back to vanilla" / Reference "What the app touches" — purge is meant to return things as they were; the game *folder* (Data, originals) is fully restored, but the app leaves an empty file + directory it created in the prefix. Harmless (Fallout 4 regenerates `plugins.txt`), hence Low.
- **Status:** Open

### QA-2: [Unicode] Mod names are not Unicode-normalized — composed vs decomposed names are distinct
- **Severity:** Low
- **Route to:** Developer
- **Stage of origin:** 1 Design
- **Build:** 9727b69
- **Steps to reproduce:**
  1. `bethmm install U.zip --name "Café"` where the é is NFC (U+00E9).
  2. `bethmm install U.zip --new --name "Café"` where the é is NFD (U+0065 U+0301).
  3. `bethmm list`
- **Expected:** Two names that render identically are either treated as the same (deduplicated/matched) or at least made distinguishable to the user; name matching should find a mod whichever normalization the user types.
- **Actual:** Two separate mods are created, both displayed as `Café` and indistinguishable in the list. Name-based matching (`disable "Café"`) is normalization-sensitive: it matches only the form stored, so the "wrong" visually-identical mod can be acted on. Staging folders are distinct (`Café` vs `Cafe´`), so there is no data collision — this is a usability/uniqueness gap, not data loss.
- **Evidence:**
  ```
  Fallout 4 -- 2 mod(s); lower in the list wins conflicts.
    1 [x] Café   1 file  overwritten by Café
    2 [x] Café   1 file  overwrites Café
  mod folders: Cafe\314\201   Caf\303\251
  ```
  (`clean_text` in `bethmm/staging.py` collapses whitespace and strips control chars but does not apply `unicodedata.normalize`.)
- **Linked AC:** Role-card text-handling standard ("the same letter in composed and decomposed form … Check every field that is … compared or must be unique"). Rare in practice (needs deliberately different normalization), hence Low.
- **Status:** Open

### QA-3: [Security] Title withheld until fixed
- **Severity:** Critical
- **Route to:** Security (private)
- **Details withheld from this report.** 1 item routed privately to Security — see `.shop/private/qa-to-security-WI-001.md`.
- **Status:** Open

---

## Enhancement ideas (not defects)

- **`enable`/`disable` wording on a failed deploy:** when a mod is enabled in the manifest but the subsequent deploy fails (e.g. read-only Data), the CLI prints `Enabled 'M2'` *before* the `! failed: link …` lines. The state is consistent and `verify` catches it, but leading with a success word then failing (exit 1) reads oddly. Consider deferring the success line until the deploy completes, or prefixing with "enabled in list; deploy incomplete".
- **`check-links` guard ordering:** the "folder has a character cmd can't pass (`& | < > ^ %`)" guard runs *after* the Wine lookup, so on a system without Wine the user sees "couldn't find Wine" instead of the special-char explanation. Only observable with Wine installed (not testable here); minor.
- **Duplicate display names:** two mods with the same display name (e.g. two Nexus files both named "main", or the NFC/NFD case above) show identical rows. A disambiguator (nexus id, or " (2)") in the list/`list` output would help the user tell them apart.
- **Leads not confirmed:** none outstanding — every suspected issue above was reproduced with the evidence shown, except the Wine-dependent `check-links` ordering nuance, which could not be exercised without Wine.
