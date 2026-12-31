import importlib.util
from pathlib import Path
import unittest


MODULE_PATH = (
	Path(__file__).parents[1]
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "semantic.py"
)
SPEC = importlib.util.spec_from_file_location("semantic", MODULE_PATH)
semantic = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(semantic)


class BuildDocumentTests(unittest.TestCase):
	def test_prompts_become_headings_and_content_is_escaped(self):
		document = semantic.buildDocument(
			"C:\\Users\\Ada> echo <ready>\n<ready>\nPS C:\\Users\\Ada> Get-Date",
			"Command Prompt & PowerShell",
		)

		self.assertIn("<h1>Command Prompt &amp; PowerShell</h1>", document)
		self.assertIn(
			'<button type="button" data-atv-action="ask-ai">'
			"Ask AI about this output</button>",
			document,
		)
		self.assertIn("<h2>C:\\Users\\Ada&gt; echo &lt;ready&gt;</h2>", document)
		self.assertIn("<h2>PS C:\\Users\\Ada&gt; Get-Date</h2>", document)
		self.assertIn("&lt;ready&gt;", document)
		self.assertNotIn("<ready>", document)

	def test_cmd_prompts_without_space_after_prompt_become_headings(self):
		document = semantic.buildDocument(
			"C:\\Users\\t-ibadawy>dir\n"
			"Directory of C:\\Users\\t-ibadawy\n"
			"C:\\Users\\t-ibadawy>pwd\n"
			"'pwd' is not recognized",
			"Command Prompt",
		)

		self.assertIn("<h2>C:\\Users\\t-ibadawy&gt;dir</h2>", document)
		self.assertIn("<h2>C:\\Users\\t-ibadawy&gt;pwd</h2>", document)

	def test_kali_root_and_user_prompts_become_headings(self):
		document = semantic.buildDocument(
			"┌──(root㉿kali)-[/home/kali]\n"
			"└─# apt update\n"
			"package output\n"
			"┌──(kali㉿kali)-[~]\n"
			"└─$ whoami\n"
			"kali",
			"SSH",
		)

		self.assertIn(
			"<h2>┌──(root㉿kali)-[/home/kali]<br>└─# apt update</h2>",
			document,
		)
		self.assertIn(
			"<h2>┌──(kali㉿kali)-[~]<br>└─$ whoami</h2>",
			document,
		)
		self.assertIn("<pre>package output</pre>", document)

	def test_git_bash_prompts_become_headings(self):
		document = semantic.buildDocument(
			"Ibrahim@DESKTOP MINGW64 /d/projects/example (main)\n"
			"$ git status\n"
			"On branch main\n"
			"Ibrahim@DESKTOP UCRT64 ~\n"
			"$ pwd\n"
			"/home/Ibrahim",
			"Git Bash",
		)

		self.assertIn(
			"<h2>Ibrahim@DESKTOP MINGW64 /d/projects/example (main)<br>"
			"$ git status</h2>",
			document,
		)
		self.assertIn(
			"<h2>Ibrahim@DESKTOP UCRT64 ~<br>$ pwd</h2>",
			document,
		)

	def test_domain_git_bash_prompts_become_headings(self):
		document = semantic.buildDocument(
			r"REDMOND\t-ibadawy@IBRASONIC UCRT64 ~" "\n"
			"$ echo auc\n"
			"auc",
			"Git Bash",
		)

		self.assertIn(
			r"<h2>REDMOND\t-ibadawy@IBRASONIC UCRT64 ~<br>"
			"$ echo auc</h2>",
			document,
		)

	def test_powershell_fixed_width_output_becomes_table(self):
		document = semantic.buildDocument(
			"PS C:\\> Get-Process\n"
			"Name          Id  CPU\n"
			"----          --  ---\n"
			"nvda        1200  4.2\n"
			"pwsh        1300  1.1",
			"PowerShell",
		)

		self.assertIn("<table>", document)
		self.assertIn('<th scope="col">Name</th>', document)
		self.assertIn("<td>nvda</td>", document)
		self.assertIn("<td>1200</td>", document)

	def test_pipe_output_becomes_table(self):
		document = semantic.buildDocument(
			"| Name | Status |\n| --- | --- |\n| API | Running |",
			"Terminal",
		)

		self.assertEqual(document.count("<table>"), 1)
		self.assertIn('<th scope="col">Status</th>', document)
		self.assertIn("<td>Running</td>", document)
		self.assertNotIn("<td>---</td>", document)

	def test_airodump_access_points_and_stations_become_separate_tables(self):
		document = semantic.buildDocument(
			"CH  8 ][ Elapsed: 4 s ][ 2018-11-22 13:44\n"
			"BSSID              PWR  Beacons    #Data, #/s  CH  MB   ENC  CIPHER AUTH ESSID\n"
			"FC:15:B4:CF:0A:55  -70        2        0    0   6  54e. WPA2 CCMP   PSK  HP-Print-55-ENVY 4500 series\n"
			"BSSID              STATION            PWR   Rate    Lost    Frames  Probe\n"
			"(not associated)   A0:63:91:43:C2:D5  -70    0 - 1      0        1  TT-D59979",
			"airodump-ng",
		)

		self.assertEqual(document.count("<table>"), 2)
		self.assertIn('<th scope="col">Beacons</th>', document)
		self.assertIn('<th scope="col">STATION</th>', document)
		self.assertIn("<td>HP-Print-55-ENVY 4500 series</td>", document)
		self.assertIn("<td>0 - 1</td>", document)
		self.assertIn("<td>TT-D59979</td>", document)

	def test_terminal_redraw_keeps_latest_airodump_snapshot(self):
		document = semantic.buildDocument(
			"\x1b[2J\x1b[H"
			"BSSID              PWR  Beacons    #Data, #/s  CH  MB   ENC  CIPHER AUTH ESSID\n"
			"00:11:22:33:44:55  -70        1        0    0   6  54e  WPA2 CCMP   PSK  old-network"
			"\x1b[H"
			"BSSID              PWR  Beacons    #Data, #/s  CH  MB   ENC  CIPHER AUTH ESSID\x1b[K\n"
			"AA:BB:CC:DD:EE:FF  -40       20       15    2  11  54e  WPA2 CCMP   PSK  latest-network\x1b[K",
			"airodump-ng",
		)

		self.assertIn("<td>latest-network</td>", document)
		self.assertNotIn("old-network", document)
		self.assertEqual(document.count("<table>"), 1)

	def test_nmap_ports_and_script_output_are_not_merged(self):
		document = semantic.buildDocument(
			"Nmap scan report for scanme.nmap.org (64.13.134.52)\n"
			"PORT      STATE  SERVICE VERSION\n"
			"22/tcp    open   ssh     OpenSSH 4.3 (protocol 2.0)\n"
			"25/tcp    closed smtp\n"
			"|_html-title: Go ahead and ScanMe!",
			"Nmap",
		)

		self.assertIn("<h3>Nmap scan report for scanme.nmap.org (64.13.134.52)</h3>", document)
		self.assertIn("<td>OpenSSH 4.3 (protocol 2.0)</td>", document)
		self.assertIn("<pre>|_html-title: Go ahead and ScanMe!</pre>", document)

	def test_headerless_packet_and_discovery_rows_become_tables(self):
		document = semantic.buildDocument(
			"35 29.947879 192.168.0.55 → 192.168.0.91 HTTP 423 HTTP/1.1 200 OK\n"
			"36 30.100000 192.168.0.91 → 192.168.0.55 TCP 60 443 → 51514 [ACK]\n"
			"172.16.193.1 00:50:56:c0:00:08 VMware, Inc.",
			"Network tools",
		)

		self.assertEqual(document.count("<table>"), 2)
		self.assertIn('<th scope="col">Info</th>', document)
		self.assertIn("<td>HTTP/1.1 200 OK</td>", document)
		self.assertIn('<th scope="col">Vendor</th>', document)
		self.assertIn("<td>VMware, Inc.</td>", document)

	def test_web_scanner_results_become_tables(self):
		document = semantic.buildDocument(
			"favicon.ico  [Status: 200, Size: 1406, Words: 5, Lines: 2, Duration: 226ms]\n"
			"admin        [Status: 301, Size: 0, Words: 1, Lines: 1, Duration: 10ms]\n"
			"/login (Status: 200) [Size: 512]\n"
			"/admin (Status: 301) [Size: 0] [--> /admin/]",
			"Web enumeration",
		)

		self.assertEqual(document.count("<table>"), 2)
		self.assertIn("<td>226ms</td>", document)
		self.assertIn("<td>/admin/</td>", document)

	def test_sqlmap_grid_hashcat_records_and_enum_heading_are_structured(self):
		document = semantic.buildDocument(
			" ==========================\n"
			"|    Target Information    |\n"
			" ==========================\n"
			"Session..........: hashcat\n"
			"Status...........: Running\n"
			"Database: master\n"
			"Table: log\n"
			"+--------+----------+\n"
			"| Column | Type     |\n"
			"+--------+----------+\n"
			"| date   | datetime |\n"
			"+--------+----------+",
			"Pentesting tools",
		)

		self.assertIn("<h3>Target Information</h3>", document)
		self.assertIn("<td>Session</td><td>hashcat</td>", document)
		self.assertIn("<h3>Database: master</h3>", document)
		self.assertIn("<h3>Table: log</h3>", document)
		self.assertIn('<th scope="col">Column</th>', document)
		self.assertIn("<td>datetime</td>", document)

	def test_metasploit_options_preserve_empty_current_setting(self):
		document = semantic.buildDocument(
			"Name           Current Setting  Required  Description\n"
			"RHOSTS                          yes       The target host(s)\n"
			"RPORT          445              yes       The target port (TCP)",
			"Metasploit",
		)

		self.assertIn("<td>RHOSTS</td><td></td><td>yes</td>", document)
		self.assertIn("<td>RPORT</td><td>445</td><td>yes</td>", document)

	def test_bracketed_tool_status_records_become_table(self):
		document = semantic.buildDocument(
			"[DATA] 6 tasks, 1 server, 1003 login tries\n"
			"[DATA] attacking service ssh on port 22\n"
			"[+] Waiting for beacon from E0:3F:49:6A:57:78",
			"Pentesting tools",
		)

		self.assertIn('<th scope="col">Status</th>', document)
		self.assertIn("<td>DATA</td>", document)
		self.assertIn("<td>+</td>", document)

	def test_lists_become_semantic_lists(self):
		document = semantic.buildDocument(
			"- first\n- second\n\n1. one\n2. two",
			"Terminal",
		)

		self.assertIn("<ul><li>first</li><li>second</li></ul>", document)
		self.assertIn("<ol><li>one</li><li>two</li></ol>", document)

	def test_ansi_sequences_are_removed(self):
		document = semantic.buildDocument("\x1b[31mError\x1b[0m", "Terminal")

		self.assertIn("<pre>Error</pre>", document)
		self.assertNotIn("\x1b", document)

	def test_blank_lines_are_removed(self):
		document = semantic.buildDocument(
			"\n\u2800\u2800\nC:\\> echo ready\u00a0\u00a0\n\u200b\nready\n   \n\n",
			"Command Prompt",
		)

		self.assertIn("<h2>C:\\&gt; echo ready</h2>", document)
		self.assertIn("<pre>ready</pre>", document)
		self.assertNotIn("<pre>\n", document)
		self.assertNotIn("\n\n", document)
		self.assertNotIn("\u2800", document)
		self.assertNotIn("\u200b", document)
		self.assertNotIn("\u00a0", document)

	def test_nonblank_content_and_format_characters_are_preserved(self):
		document = semantic.buildDocument(
			"first value\nArabic \u200ftext\nemoji \U0001f469\u200d\U0001f4bb\nlast value",
			"Terminal",
		)

		self.assertIn("first value", document)
		self.assertIn("Arabic \u200ftext", document)
		self.assertIn("emoji \U0001f469\u200d\U0001f4bb", document)
		self.assertIn("last value", document)

	def test_detected_line_is_first_focusable_heading(self):
		document = semantic.buildDocument(
			"C:\\> long-command\nfirst\nTARGET complete\nlast",
			"Command Prompt",
			detectedLine="TARGET complete",
		)

		target = '<h1 id="detectedResult" tabindex="0" autofocus>TARGET complete</h1>'
		self.assertIn(target, document)
		self.assertLess(document.index(target), document.index("<h2>Command Prompt</h2>"))
		self.assertIn("<pre>first\nTARGET complete\nlast</pre>", document)

	def test_clean_text_removes_blank_padding_for_result_browser(self):
		self.assertEqual(
			semantic.cleanText("first\u00a0\u00a0\n\u2800\u2800\nsecond   "),
			"first\nsecond",
		)

	def test_search_matches_are_case_insensitive_and_include_line_numbers(self):
		self.assertEqual(
			semantic.findSearchMatches(
				"first Target\n\nsecond\nthird target",
				"target",
			),
			[
				{
					"line": "first Target",
					"lineIndex": 0,
					"lineNumber": 1,
					"lineOccurrence": 0,
					"keywordOccurrence": 0,
				},
				{
					"line": "third target",
					"lineIndex": 2,
					"lineNumber": 3,
					"lineOccurrence": 0,
					"keywordOccurrence": 1,
				},
			],
		)

	def test_search_matches_track_repeated_lines_and_keywords(self):
		self.assertEqual(
			semantic.findSearchMatches(
				"target target\nother\nTARGET TARGET",
				"target",
			),
			[
				{
					"line": "target target",
					"lineIndex": 0,
					"lineNumber": 1,
					"lineOccurrence": 0,
					"keywordOccurrence": 0,
				},
				{
					"line": "TARGET TARGET",
					"lineIndex": 2,
					"lineNumber": 3,
					"lineOccurrence": 1,
					"keywordOccurrence": 2,
				},
			],
		)

	def test_results_document_links_to_highlighted_structured_content(self):
		document = semantic.buildResultsDocument(
			"C:\\> echo target\nName  Value\n----  -----\nitem  target",
			"Command Prompt",
			[{"line": "C:\\> echo target"}, {"line": "item  target"}],
			"target",
			autoFocus=True,
		)

		self.assertEqual(document.count('<span role="link" tabindex="0"'), 2)
		self.assertNotIn('href="#detectedResult', document)
		self.assertNotIn("location.hash=", document)
		self.assertIn('data-atv-result-target="detectedResult0"', document)
		self.assertIn('aria-controls="detectedResult0"', document)
		self.assertIn("getElementById('detectedResult0')", document)
		self.assertNotIn("getElementById('detectedResult1')", document)
		self.assertEqual(document.count("target.focus()"), 1)
		self.assertNotIn("target.scrollIntoView()", document)
		self.assertNotIn("window.getSelection()", document)
		self.assertIn('id="detectedResult1" tabindex="0"><mark>target</mark>', document)
		self.assertNotIn("AccessibleTerminalViewer result", document)
		self.assertIn(
			'<td>item</td><td><span id="detectedResult1"',
			document,
		)
		self.assertEqual(document.count("<h1>Detected results</h1>"), 1)
		self.assertNotIn('aria-label="Detected results"', document)
		self.assertIn('id="detectedResult0"', document)
		self.assertIn("<mark>target</mark>", document)
		self.assertIn("<table>", document)

	def test_results_map_to_newest_matching_terminal_content(self):
		document = semantic.buildResultsDocument(
			"old target\nC:\\> run\nnew target",
			"Command Prompt",
			[{"line": "new target"}],
			"target",
		)

		anchor = 'id="detectedResult0"'
		self.assertGreater(document.index(anchor), document.index("C:\\&gt; run"))
		self.assertGreater(document.index(anchor), document.index("new ", document.index("C:\\&gt; run")))

	def test_result_is_not_rendered_separately_when_content_is_gone(self):
		document = semantic.buildResultsDocument(
			"C:\\> current\ncurrent output",
			"Command Prompt",
			[{"line": "old target"}],
			"target",
		)

		self.assertNotIn("detectedResult0", document)
		self.assertNotIn("old target", document)


if __name__ == "__main__":
	unittest.main()
