# AccessibleTerminalViewer

AccessibleTerminalViewer is an NVDA add-on by Ibrahim Badawy that turns terminal
scrollback into a structured, navigable document. It supports:

- Command Prompt.
- Windows PowerShell.
- PowerShell.
- Windows Terminal.

The add-on requires NVDA 2024.1 or later and is last tested with NVDA 2026.3.1.
The source, releases, and issue tracker are available in this repository.

## Features

- Captures the complete terminal text exposed through Windows accessibility APIs.
- Presents command prompt lines as level-2 headings.
- Detects common fixed-width, pipe-delimited, and Unicode-bordered tables.
- Converts numbered and bulleted terminal output into semantic lists.
- Preserves unclassified output as preformatted text.
- Removes blank-only rows, invisible padding, ANSI escape sequences, and trailing
  terminal padding without discarding visible content.
- Provides NVDA browse-mode quick navigation for headings, tables, lists, and
  list items.
- Includes Copy and Close controls in the structured viewer.
- Captures and processes large terminal snapshots in background threads.
- Monitors a selected terminal for new case-insensitive text.
- Offers one-shot and continuous monitoring modes.
- Shows detections in an accessible two-pane result browser.
- Includes local analyzing, viewer-opened, and detection sound cues.
- Checks GitHub Releases for updates and can install a verified update.
- Automatically removes the obsolete `terminalVirtualView` add-on after restart.
- Disables all functionality on secure screens.

## Installation

1. Download `AccessibleTerminalViewer-1.0.0.nvda-addon` from the
   [latest GitHub release](https://github.com/ibrasonic/AccessibleTerminalViewer/releases/latest).
2. Open the downloaded package.
3. Confirm installation in NVDA.
4. Restart NVDA.

If the obsolete Terminal Virtual View add-on is installed, AccessibleTerminalViewer
schedules it for removal. Restarting NVDA is required so only the current add-on
handles NVDA+Shift+V.

When reinstalling a replacement package that has the same version number, NVDA
cannot discover it as a newer update. Install that package manually and restart
NVDA.

## Opening the structured terminal viewer

1. Place focus in a supported terminal.
2. Press **NVDA+Shift+V once**.
3. `AnalyzingSound.mp3` plays while the terminal is captured.
4. `ViewerSound.mp3` plays when the structured viewer opens.

A single press waits for NVDA's configured multi-press timeout plus a small
safety margin. This brief wait distinguishes a single press from the monitoring
double press and prevents both actions from running at the same time.

The viewer is a snapshot. Close it and open it again after terminal output
changes.

### Structured viewer navigation

- **H** or **Shift+H:** next or previous command heading.
- **T** or **Shift+T:** next or previous detected table.
- NVDA table navigation commands: move between table rows and cells.
- **L** or **Shift+L:** next or previous list.
- **I** or **Shift+I:** next or previous list item.
- **Ctrl+Shift+C:** activate NVDA's Copy control.
- **Escape** or **Close:** close the viewer and return to the terminal.

Prompt recognition includes standard CMD prompts such as
`C:\Users\Name>dir`, PowerShell prompts such as `PS C:\> Get-Process`, and
common Unix-style prompts exposed by supported terminal controls.

Table detection depends on the layout preserved by the terminal accessibility
interface. If alignment or separators are not exposed, the content remains
available as preformatted text rather than being discarded.

## Monitoring terminal output

Monitoring watches only the terminal where it was configured.

### Start monitoring

1. Focus the terminal to monitor.
2. Press **NVDA+Shift+V twice quickly**.
3. Enter a keyword, complete line, or other text.
4. Choose a monitoring lifetime:
   - **Stop after the first detection.**
   - **Continue and collect results until stopped.**
5. Optionally select **Show the viewer automatically on the first detection**.
6. Activate OK.

Matching is case-insensitive and uses "contains" matching. Text that already
exists when monitoring begins becomes the baseline and does not trigger a
detection. Only new appearances after monitoring starts are reported.

Monitoring is not persisted across NVDA restarts.

### Monitoring behavior

- `DetectedSound.mp3` plays when one or more new matching lines are found.
- One-shot monitoring stops after the first detection.
- If automatic display is selected, the result browser opens on the first
  detection and focus moves to the matching keyword in terminal content.
- Continuous monitoring keeps collecting results.
- A normal single NVDA+Shift+V can still open a standard snapshot while
  continuous monitoring remains active.
- Double-press NVDA+Shift+V again to stop continuous monitoring and open all
  collected results.
- If no match was collected, NVDA reports that monitoring stopped without a
  detection.

Monitoring uses terminal text-change events and an incremental end-of-buffer
cursor, with a lightweight fallback check. It reads newly appended output
instead of repeatedly capturing and processing the complete scrollback.

## Detection result browser

The modeless result browser contains:

- A detected-results list on the left.
- The complete cleaned terminal snapshot on the right.
- **Focus Content**, **Open Structured Viewer**, and **Close** buttons.

Use the result browser as follows:

1. Use Up Arrow and Down Arrow in the results list.
2. Each selection updates the keyword selection in the terminal-content pane.
3. Press Enter, double-click a result, or activate **Focus Content**.
4. Focus moves to the content pane and the matching keyword is selected.
5. Navigate around the surrounding terminal text with normal NVDA review and
   editing commands.
6. Activate **Open Structured Viewer** to open the selected result in the
   heading/table/list-based viewer.

The window is modeless and does not block NVDA's event loop.

## Sound cues

The three bundled MP3 files are played locally through Windows multimedia
support:

- `AnalyzingSound.mp3`: terminal capture started.
- `ViewerSound.mp3`: structured viewer opened.
- `DetectedSound.mp3`: monitored text detected.

No sound or terminal content is uploaded for sound playback.

## Updates

Approximately ten seconds after NVDA starts, AccessibleTerminalViewer checks:

`https://api.github.com/repos/ibrasonic/AccessibleTerminalViewer/releases/latest`

If a newer version is available, the add-on offers to download and install its
`.nvda-addon` release asset. Before installation, it verifies that:

- The downloaded file is a valid NVDA add-on bundle.
- The manifest add-on name is `AccessibleTerminalViewer`.
- The manifest version matches the GitHub release tag.

After installation, the add-on offers to restart NVDA.

The unassigned **Check AccessibleTerminalViewer for updates** command is
available under Text Review in NVDA's Input Gestures dialog. Use it for a manual
check.

## Privacy and security

- Terminal content remains on the computer and is not sent to GitHub or another
  service.
- Network access is used only for GitHub release update checks and downloads.
- Update downloads use HTTPS and are validated as an NVDA add-on with the
  expected name and version.
- The viewer safely escapes terminal text before adding semantic HTML.
- The add-on is disabled on sign-in, UAC, and other secure screens.

## Limitations

- The add-on can display only text exposed by the terminal's accessibility
  interface.
- Text removed from the terminal scrollback cannot be recovered.
- Some terminal applications may flatten visual tables into one value per line;
  those layouts cannot always be reconstructed reliably.
- The structured viewer is a snapshot, not a live terminal.
- Monitoring observes newly appended text after monitoring starts.
- Closing a result window does not restart monitoring after one-shot monitoring
  has stopped.

## Troubleshooting

### The shortcut does nothing or reports an unsupported terminal

- Confirm focus is inside Command Prompt, Windows PowerShell, PowerShell, or
  Windows Terminal.
- Restart NVDA after installing or replacing the package.
- Confirm only AccessibleTerminalViewer, not the obsolete Terminal Virtual View,
  is enabled in the Add-on Store.

### The viewer contains no text or only a title

- Move focus into the terminal text area before pressing the shortcut.
- Confirm the terminal exposes its text through Windows accessibility APIs.
- Try reopening the viewer after terminal output has appeared.

### Monitoring does not detect existing text

This is intentional. Existing content is the baseline. Produce the keyword
again after monitoring starts.

### Monitoring does not detect another terminal

Monitoring is intentionally scoped to the terminal where it was configured.
Stop monitoring and configure it again from the other terminal.

### A replacement 1.0.0 package is not offered as an update

Update comparison requires a greater version. Download and reinstall a
same-version replacement manually, then restart NVDA.

### Sound playback fails

Confirm the package contains the three files under `sounds` and that Windows
multimedia MP3 support is available.

## Development

### Repository layout

- `addon/manifest.ini`: add-on identity and NVDA compatibility.
- `addon/globalPlugins/terminalVirtualView/`: capture, parsing, monitoring,
  dialogs, sounds, and updates.
- `addon/installTasks.py`: migration from the obsolete add-on identity.
- `doc/en/readme.html`: documentation packaged for NVDA's Add-on Store.
- `tests/`: focused parser, detector, updater, installer, and responsiveness
  tests.
- `build.ps1`: reproducible Windows package builder.
- `.github/workflows/release.yml`: test, build, artifact, and tag-release
  automation.

### Build

```powershell
.\build.ps1
```

The installable package is written to `dist`.

### Test

```powershell
python -m unittest discover -s tests -v
```

### Release

1. Update `version` in `addon/manifest.ini` when a version increase is intended.
2. Update the package names in `build.ps1`.
3. Run the tests and build locally.
4. Commit and push the source.
5. Create and push a matching tag such as `v1.0.0`.

The GitHub Actions workflow tests, compiles, builds, uploads an artifact, and
publishes the `.nvda-addon` asset for version tags. The manifest version and tag
must match. Published release assets should remain immutable, particularly
after submission to the NVDA Add-on Store.

## Support, author, and license

- Author: Ibrahim Badawy
- Email: ibrahim.m.badawy@gmail.com
- Issues: https://github.com/ibrasonic/AccessibleTerminalViewer/issues
- Releases: https://github.com/ibrasonic/AccessibleTerminalViewer/releases
- License: GNU General Public License version 2 or later
