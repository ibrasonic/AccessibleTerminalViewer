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
