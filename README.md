# AccessibleTerminalViewer

AccessibleTerminalViewer is an NVDA add-on by Ibrahim Badawy for Command Prompt,
Windows PowerShell, PowerShell, Windows Terminal, and Git Bash.

It turns terminal sessions into accessible, web-like structured documents with
quick navigation, direct search, continuous monitoring, retained fast output,
and optional AI assistance with safely reviewed command suggestions. NVDA lists
the add-on as **AccessibleTerminalViewer** in the Installed Add-ons view.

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
- Optional Groq or Google Gemini assistance can explain the current snapshot and
  provide separately reviewable command suggestions.

Requires NVDA 2024.1 or later. Last tested with NVDA 2026.3.1.

## Installation

1. Download the package from
   [GitHub Releases](https://github.com/ibrasonic/AccessibleTerminalViewer/releases/latest).
2. Open it and confirm installation in NVDA.
3. Restart NVDA.

The installer removes the obsolete `terminalVirtualView` add-on after restart.

## Open the terminal viewer

Focus a supported terminal and press **NVDA+Shift+V**. The viewer opens
independently without stopping active monitoring.

- **H** or **Shift+H:** move between command headings.
- **T** or **Shift+T:** move between tables.
- **L** or **Shift+L:** move between lists.
- **I** or **Shift+I:** move between list items.
- **Ctrl+F:** search the current terminal snapshot. Typing filters an accessible
  list of matching lines with their structured-output line numbers. Activate a
  result to return directly to that occurrence in the original terminal viewer.
- Use NVDA's table commands to navigate cells.
- **Ctrl+Shift+C:** copy the viewer content.
- **Escape:** close the viewer.

The viewer is a snapshot. Open it again after terminal output changes.

## Ask AI about terminal output

The viewer contains an **Ask AI about this output** button. It opens a separate,
modeless chat window and uses the cleaned terminal snapshot as hidden context.
Conversation messages are exposed as an accessible list:

- **Up Arrow** and **Down Arrow:** move between conversation messages.
- **Enter** on a conversation message: open its complete plain-text content for
  reading with the Arrow keys.
- **Escape** in an opened message: return to the conversation.
- **Ctrl+C** on a conversation message: copy that complete message.
- **Enter** in the message field: send.
- **Shift+Enter:** insert a new line.
- **Stop:** ignore a pending response while its network operation finishes in
  the background.

Configure the feature under **NVDA Settings, AccessibleTerminalViewer AI**:

1. Select Groq or Google Gemini.
2. Enter the provider's API key. Keys are stored in Windows Credential Manager,
   not in NVDA's configuration file.
3. Optionally test the selected provider.
4. Keep likely-secret redaction enabled.

The free-tier defaults are `openai/gpt-oss-120b` for Groq and `gemini-helium`
for Google Gemini. The default context limit is 12,000 characters to remain
practical with free request and token quotas. Repeated context is positioned for
provider prompt caching; embeddings are not used.

AI responses may include a separate accessible list of suggested commands.
Commands are never executed automatically. Command insertion and execution are
disabled by default. If enabled in settings, reviewing a suggestion displays
the exact command, target terminal, explanation, elevation indication, and
cautions. **Insert without executing** is the default action. **Execute**
requires explicit approval for that command and sends it only to the original
terminal window if that window can still be verified.

## Monitor terminal output

Press **NVDA+Shift+M** in the terminal you want to monitor.

1. Enter text to detect. Matching is case-insensitive.
2. Choose whether to stop after the first result or continue collecting results.
3. Optionally show results automatically on the first detection.

Only new text appearing after monitoring starts is detected. For continuous
monitoring, press **NVDA+Shift+M** again to stop. You can open one-time viewer
snapshots with **NVDA+Shift+V** while monitoring continues.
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

- Terminal content stays on your computer unless you explicitly ask AI. The
  cleaned context and chat messages are then sent to the selected provider.
- Google states that content submitted through its free API tier may be used to
  improve its products. Review the current terms for the selected provider.
- Secret redaction is best effort and cannot guarantee that every credential or
  private value is removed.
- AI explanations and commands can be incorrect. Terminal output is treated as
  untrusted data, and every command must be reviewed by the user.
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
