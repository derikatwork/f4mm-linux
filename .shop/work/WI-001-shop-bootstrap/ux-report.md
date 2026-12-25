# UX report — WI-001 baseline review of main 9727b69

## Round 1 — 2026-12-25

**Reviewer:** Front-End Designer (acting role).

**Summary:**
- **States checked:** 7 states of the running GUI, all captured offscreen at 1280×800 unless noted:
  - normal, with 3 mods, one disabled;
  - Plugins tab with a missing master;
  - no games found;
  - a game with no mods;
  - damaged manifest;
  - small window, 900×560;
  - 200% zoom (`QT_SCALE_FACTOR=2`).
- **Other checks:** a keyboard pass, contrast measured from the live palette, and accessible names.
- **Findings:** 7 (Medium 2 · Low 5).
- **Evidence files:**
  - the JSON dumps are in `evidence/ux/`;
  - the screenshots are kept out of the public repo, because every committed image must be in ASSETS.md and these are throwaway. They are in the shop's local `.shop/private/evidence/`, and the scripts make them again.
- **Tool:** a script (`evidence/ux_review.py` and `evidence/ux_more.py`; run `QT_QPA_PLATFORM=offscreen .venv/bin/python -I evidence/ux_review.py <out-dir> <state>`) builds a throwaway home with an invented Fallout 4 install, runs the real `MainWindow`, and saves `widget.grab()` screenshots plus a JSON dump of the focus order, palette and action states.

**What works well:**
- At 200% zoom nothing overlaps or clips, apart from UX-4.
- The keyboard Tab order is logical and loops cleanly: game list → Mods/Plugins tabs → list → detail tabs → details → Messages.
- Space toggles the selected mod, Ctrl+Up/Down moves it, F2 renames it, Del uninstalls it and F5 refreshes.
- Every menu has an Alt mnemonic.
- A missing master is shown in the Notes column as words ("needs DLCNukaWorld.esm"), not by colour alone.
- Dialog error text (`#c0392b` on `#efefef`) measures 4.73:1, which passes AA.
- With no games found, the Messages pane says what to do, and the actions that need a game are disabled.

**Not run:**
- A real screen reader (Orca): it can't run offscreen. Accessible names were inspected programmatically instead.
- A real dark desktop theme: the dark check used a hand-made palette, and its light alternate rows are an artefact of that palette, not an app defect.

### UX-1: Mod list and Plugins tab — disabled rows are too faint to read
- **Type:** Accessibility
- **Heuristic or guideline:** WCAG 2.2 1.4.3 Contrast (Minimum), 4.5:1 for text
- **What the user experiences:** A disabled mod, or a plugin that is switched off, is drawn in the palette's *disabled* text colour, `#bebebe` on `#ffffff`. That measures **1.86:1**. These rows are content the user still selects, reorders and reads, not inactive controls, so WCAG's exemption for inactive controls doesn't apply. Many people, and anyone on a dim laptop screen, can't read the names.
- **Recommended change:** dim disabled rows with a colour that keeps at least 4.5:1, such as a mid grey from the active palette's text colour (for example `#595959` on white, 7:1), worked out from the palette so dark themes keep working. The unticked checkbox already carries the meaning.
- **Severity:** Medium
- **Route to:** Developer
- **Stage of origin:** 1 Design (no colour tokens or contrast rule defined)
- **Evidence:** `.shop/private/evidence/normal-mods.png` (the "Quiet Mod" row). Palette from `normal-info.json`: `DisabledText #bebebe`, `Base #ffffff`. Code: `bethmm/gui/models.py:100-101` and `:249-250`.
- **Status:** Moved to the backlog: WI-005 in `.shop/backlog.md`. It is pre-existing in the desktop app, which WI-001 doesn't change.

### UX-2: Plugins tab — problem rows use pure red at 4.0:1
- **Type:** Accessibility
- **Heuristic or guideline:** WCAG 2.2 1.4.3
- **What the user experiences:** A plugin with a missing master, a late master or a missing file is drawn in `Qt.GlobalColor.red` (`#ff0000`), which measures 4.00:1 on white. The words in Notes keep the meaning, but the text itself falls short of AA.
- **Recommended change:** use a darker red that passes on the palette's base colour, for example `#c0392b` (5.4:1 on white), the colour the dialogs already use. Keep one "danger" colour across the app.
- **Severity:** Low
- **Route to:** Developer
- **Stage of origin:** 1 Design
- **Evidence:** `.shop/private/evidence/normal-plugins.png` and `.shop/private/evidence/zoom-plugins.png`; `bethmm/gui/models.py:247-248`.
- **Status:** Moved to the backlog: WI-005 in `.shop/backlog.md`. It is pre-existing in the desktop app, which WI-001 doesn't change.

### UX-3: Main window — a damaged manifest shows false numbers and gives no way forward
- **Type:** Usability (Nielsen #1 visibility of system status, #9 help users recover from errors)
- **What the user experiences:**
  - With an unreadable `manifest.db`, the mod list is empty, but the status bar says **"0 mod(s), 0 enabled · 0 symlink(s) deployed"**. The app doesn't know that; it states it as fact, while links may well be in the game folder.
  - Deploy, Purge and Verify stay enabled. Pressing Deploy shows "Couldn't do that" with only the raw `…/manifest.db is not a readable manifest: file is not a database`.
  - Nothing says what to do next, and the same two error lines are written to Messages again on every refresh.
- **Recommended change:**
  - When the manifest can't be read, the status bar says so ("The app's records can't be read").
  - The actions that need the records are disabled.
  - One message names the file and the way back: restore a backup, which needs DBA-1, or see the README's Troubleshooting section.
- **Severity:** Medium
- **Route to:** Developer and Designer
- **Stage of origin:** 1 Design (no error state designed for the main window)
- **Evidence:** `.shop/private/evidence/damaged-mods.png`; `more-damaged.json`: `status "… 0 mod(s), 0 enabled · 0 symlink(s) deployed"`, `act_deploy: true`, `after_deploy_told: ("Couldn't do that", "…manifest.db is not a readable manifest: file is not a database")`, and the messages tail shows the lines repeated.
- **Status:** Moved to the backlog: WI-003 in `.shop/backlog.md`. It is pre-existing in the desktop app, which WI-001 doesn't change.

### UX-4: Files tab — the "In the game folder" column header is cut off
- **Type:** Visual consistency
- **What the user experiences:** At the default widths, at both 100% and 200% zoom, the header reads "In the game folc".
- **Recommended change:** size the column to its header, or let the last-but-one column stretch.
- **Severity:** Low
- **Route to:** Developer
- **Stage of origin:** 2 Build
- **Evidence:** `.shop/private/evidence/normal-mods.png`, `.shop/private/evidence/zoom-plugins.png` (right pane).
- **Status:** Moved to the backlog: WI-005 in `.shop/backlog.md`. It is pre-existing in the desktop app, which WI-001 doesn't change.

### UX-5: Mod list and details — the empty states give no guidance
- **Type:** Usability (Nielsen #10 help and documentation, #6 recognition rather than recall)
- **What the user experiences:**
  - A game with no mods yet shows an empty white table. Nothing says "Install a mod", and nothing hints that archives can be dragged onto the window, which the app supports.
  - The Files and Conflicts panes are blank until a mod is selected, again with no hint.
- **Recommended change:** placeholder text in the empty list ("No mods yet. Click Install, or drag a mod archive here.") and in the details panes ("Select a mod to see its files.").
- **Severity:** Low
- **Route to:** Developer and Designer
- **Stage of origin:** 1 Design (empty states not specified)
- **Evidence:** `.shop/private/evidence/nomods-mods.png`, `.shop/private/evidence/normal-mods.png` (right pane).
- **Status:** Moved to the backlog: WI-005 in `.shop/backlog.md`. It is pre-existing in the desktop app, which WI-001 doesn't change.

### UX-6: Main window — the main controls have no accessible names
- **Type:** Accessibility
- **Heuristic or guideline:** WCAG 2.2 4.1.2 Name, Role, Value; 1.3.1
- **What the user experiences:** A screen reader announces the game list as just "combo box", because the visible " Game: " label isn't linked to it as a buddy. The mod table, the plugin table and the conflicts tree have no names either.
- **Recommended change:** `setAccessibleName` on the game list ("Game"), the mod list ("Mods"), the plugin list ("Plugins"), and the file and conflict views. Alternatively, make the label a buddy of the combo.
- **Severity:** Low
- **Route to:** Developer
- **Stage of origin:** 2 Build
- **Evidence:** `normal-info.json` → `unnamed_visible_controls`: `QComboBox acc=''`, `ModTable acc=''` (two), `QTreeWidget acc=''`. `more-nomods.json` → tab order shows `QComboBox:` with no name.
- **Status:** Moved to the backlog: WI-005 in `.shop/backlog.md`. It is pre-existing in the desktop app, which WI-001 doesn't change.

### UX-7: Status bar — at small widths the counts are cut off and the long path stays
- **Type:** Responsive
- **What the user experiences:** The status bar starts with the full game path. At 900 px wide, the useful part ("3 mod(s), 2 enabled · 3 symlink(s) deployed") is cut to "3 mod(s), 2 ena".
- **Recommended change:** put the counts first and the path last. The full path can go in the bar's tooltip.
- **Severity:** Low
- **Route to:** Developer
- **Stage of origin:** 1 Design
- **Evidence:** `.shop/private/evidence/small-mods.png`.
- **Status:** Moved to the backlog: WI-005 in `.shop/backlog.md`. It is pre-existing in the desktop app, which WI-001 doesn't change.

## Round 2 — this item's own text, and sign-off (2026-12-25, revision 2)

**Reviewer:** Front-End Designer (acting role). Review 1 found that this report had no sign-off, no review of WI-001's own text, and UX-1 to UX-7 still marked Open.

**Routing:** UX-1 to UX-7 are pre-existing in the desktop app, which WI-001 doesn't change. UX-3 goes with the damaged-manifest work in WI-003, and the rest to WI-005, as `.shop/backlog.md` already listed. Each status above now says so.

**WI-001's own text, read against the app and the README:**

| Text | Checked | Result |
| --- | --- | --- |
| Bug report form | Every field says what to give and why. The version command matches where the README's step 3 clones the app (`~/f4mm-linux`). The log path matches `bethmm/paths.py`. *Help ▸ Open the log file* exists (`main_window.py`). It asks people to remove anything personal from logs. | OK |
| Feature request form | It asks for the problem before the solution, and the game list matches the bug form. | OK |
| Issue chooser (`config.yml`) and SECURITY.md | The steps are plain and numbered, and the examples are in the user's terms. Both send people to GitHub's private reporting form, which works only once the owner turns it on (BL-5, an assumption for the owner). Until then they lead to a page that doesn't exist. | OK once BL-5 is done; that is the owner's step, not a text defect |
| README's new Contributing and License sections | They are short and link each file, and the trademark notice is plain. | OK |
| CONTRIBUTING.md (revision 2) | Commands for both distributions, each shown separately. Revision 2 adds the gitleaks install for Ubuntu 24.04, with the error people would otherwise see, `unknown command "git"`. | OK |
| Pull request template | A checklist a contributor can tick, matching CONTRIBUTING's commands. | OK |

**Evidence paths:** 9 references to `shots/` were corrected to `.shop/private/evidence/`, where the screenshots are (review 1 nit).

**Open items in this report:** none. UX-1 to UX-7 are in the backlog.

Designer sign-off for WI-001: zero open items in ux-report.md; WI-001's own text reviewed (revision 2). — 2026-12-25
