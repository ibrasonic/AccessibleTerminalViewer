# AccessibleTerminalViewer

AccessibleTerminalViewer is an NVDA add-on by Ibrahim Badawy for Command Prompt, PowerShell, and
Windows Terminal. Press **NVDA+Shift+V** while focused in a terminal to open a
structured browse-mode snapshot.

The add-on turns detected prompts into headings, common tabular output into
real HTML tables, and list-like output into lists. Unclassified content remains
preformatted, while blank-only terminal rows are removed.

The add-on is last tested with **NVDA 2026.3.1**.

## Sounds and terminal monitoring

- A single **NVDA+Shift+V** plays the analyzing sound while capturing the
  terminal and the viewer sound when the structured view opens.
- Press **NVDA+Shift+V twice quickly** to monitor the current terminal for text.
- Enter any keyword, line, or text. Matching is case-insensitive and detects
  new appearances after monitoring starts.
- Choose whether monitoring stops after the first detection or continues
  collecting results until manually stopped.
- Optionally show the viewer automatically on the first detection. The detected
  line is placed first so NVDA starts at that result.
- To stop continuous monitoring, press **NVDA+Shift+V twice quickly** again.
  A two-pane result browser opens with detected results on the left and the
  complete cleaned terminal content on the right. Arrow through results to
  update the highlighted match. Press Enter or Focus Content to move NVDA to
  the keyword in the content. Open Structured Viewer remains available.

Monitoring uses an incremental end-of-buffer cursor. It does not repeatedly
read and reprocess the complete terminal scrollback. Complete content is
captured in the background only when a viewer is opened.

Single-press handling waits for NVDA's configured multi-press timeout before
opening the viewer. This prevents a double press from accidentally starting a
full capture before the monitoring dialog opens.

Installing AccessibleTerminalViewer automatically schedules the obsolete
`terminalVirtualView` add-on for removal. Restart NVDA after installation so
only the current add-on handles NVDA+Shift+V.

## Updates

AccessibleTerminalViewer checks the latest public GitHub Release shortly after
NVDA starts. When a newer version is available, it offers to download, verify,
and install the `.nvda-addon` package. A manual **Check
AccessibleTerminalViewer for updates** command is available in NVDA's Input
Gestures dialog.

Release tags and the packaged manifest must use the same version, for example
`v1.0.0` and `version = 1.0.0`.

## Build

Run:

```powershell
.\build.ps1
```

The installable package is created in `dist`.

Pushing a tag such as `v1.0.0` runs the GitHub Actions workflow and publishes
the generated package as a GitHub Release asset.

## Test

Run:

```powershell
python -m unittest discover -s tests -v
```
