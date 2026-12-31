# AccessibleTerminalViewer

AccessibleTerminalViewer is an NVDA add-on by Ibrahim Badawy for Command Prompt,
Windows PowerShell, PowerShell, Windows Terminal, Git Bash, and the Visual
Studio Code integrated terminal.

It presents terminal output as a structured browse-mode document:

- Command lines become headings.
- Supported tabular output becomes tables.
- Popular Kali Linux and pentesting output is recognized, including Aircrack-ng
  live tables, Nmap ports, TShark packets, network discovery, Metasploit
  options, web enumeration results, SQL tables, and cracking-tool status.
- Screen-redrawing tools such as airodump-ng show their latest coherent tables
  instead of repeated refresh snapshots.
- Numbered and bulleted output becomes lists.
- Other output remains readable as preformatted text.
- Blank-only rows and invisible terminal padding are removed.

Requires NVDA 2024.1 or later. Last tested with NVDA 2026.3.1.

## Installation

1. Download the package from
   [GitHub Releases](https://github.com/ibrasonic/AccessibleTerminalViewer/releases/latest).
2. Open it and confirm installation in NVDA.
3. Restart NVDA.

The installer removes the obsolete `terminalVirtualView` add-on after restart.

## Open the terminal viewer

Focus a supported terminal and press **NVDA+Shift+V**. The viewer opens
immediately without waiting for a second key press.

In VS Code, keep focus in the integrated terminal and use the same shortcut.
The add-on reads the accessible terminal scrollback from top to bottom, restores
the terminal to the latest output, and opens the captured content in the
structured viewer. It does not open VS Code's Accessible View.

- **H** or **Shift+H:** move between command headings.
- **T** or **Shift+T:** move between tables.
- **L** or **Shift+L:** move between lists.
- **I** or **Shift+I:** move between list items.
- Use NVDA's table commands to navigate cells.
- **Ctrl+Shift+C:** copy the viewer content.
- **Escape:** close the viewer.

The viewer is a snapshot. Open it again after terminal output changes.

## Monitor terminal output

Press **NVDA+Shift+M** in the terminal you want to monitor.

1. Enter text to detect. Matching is case-insensitive.
2. Choose whether to stop after the first result or continue collecting results.
3. Optionally show results automatically on the first detection.

Only new text appearing after monitoring starts is detected. For continuous
monitoring, press **NVDA+Shift+M** again to stop.
In Windows Terminal, live output is retained while monitoring so fast output
can still be detected after it leaves the terminal's scrollback.
For native Git Bash, the add-on securely enables mintty's built-in logging only
while monitoring and reads its per-session temporary log. Managed logging
settings are installed when NVDA loads the add-on, with logging disabled by
default. A log can be reused for multiple monitoring sessions in the same Git
Bash window and is removed when that terminal closes, NVDA exits, or NVDA next
starts.

The result window is a structured browse-mode document with:

- Detected results on the left.
- Complete structured terminal content on the right.

Navigate the result links and press Enter. Each link moves NVDA's virtual cursor
to the matching highlighted keyword in the structured content. The content
keeps the same heading, table, and list navigation as the standard viewer.

## Sounds

- `AnalyzingSound.mp3`: terminal capture started.
- `ViewerSound.mp3`: viewer opened.
- `DetectedSound.mp3`: monitored text detected.

## Updates

The add-on checks GitHub Releases after NVDA starts. It offers to download and
install newer versions after verifying the add-on name and version.

A manual **Check AccessibleTerminalViewer for updates** command is available in
NVDA's Input Gestures dialog under Text Review.

## Important notes

- Terminal content stays on your computer. Network access is used only for
  GitHub update checks and downloads.
- The add-on works only with text exposed by the terminal accessibility API.
- Snapshot viewing cannot recover text already removed from terminal scrollback.
- Native Git Bash can retain complete new output only while monitoring is active.
- Some visually formatted tables may remain preformatted if the terminal does
  not expose their layout.
- The add-on is disabled on secure screens.

## Development

Build:

```powershell
.\build.ps1
```

Test:

```powershell
python -m unittest discover -s tests -v
```

## Support

- Author: Ibrahim Badawy
- Email: ibrahim.m.badawy@gmail.com
- Issues: https://github.com/ibrasonic/AccessibleTerminalViewer/issues
- License: GNU General Public License version 2 or later
