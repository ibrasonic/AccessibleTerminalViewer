import importlib.util
from pathlib import Path
import unittest


MODULE_PATH = (
	Path(__file__).parents[1]
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "detector.py"
)
SPEC = importlib.util.spec_from_file_location("detector", MODULE_PATH)
detector = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(detector)


class DetectorTests(unittest.TestCase):
	def test_existing_match_is_baseline_not_detection(self):
		text = "ready\nTARGET already present"
		self.assertEqual(
			detector.findNewMatchingLines(text, text, "target"),
			[],
		)

	def test_new_match_is_case_insensitive(self):
		previous = "starting\n"
		current = "starting\nBuild TARGET completed\n"
		self.assertEqual(
			detector.findNewMatchingLines(previous, current, "target"),
			[(1, "Build TARGET completed")],
		)

	def test_keyword_appended_to_existing_prompt_line_is_detected(self):
		previous = "C:\\>"
		current = "C:\\>echo finished"
		self.assertEqual(
			detector.findNewMatchingLines(previous, current, "FINISHED"),
			[(0, "C:\\>echo finished")],
		)

	def test_shifted_terminal_buffer_detects_new_content(self):
		previous = "old line\nshared line\n"
		current = "shared line\nnew target line\n"
		self.assertEqual(
			detector.findNewMatchingLines(previous, current, "target"),
			[(1, "new target line")],
		)

	def test_scrollback_shrinking_to_existing_suffix_does_not_retrigger(self):
		previous = "old line\ntarget already seen\n"
		current = "target already seen\n"
		self.assertEqual(
			detector.findNewMatchingLines(previous, current, "target"),
			[],
		)

	def test_second_occurrence_appended_to_existing_line_is_detected(self):
		previous = "target one"
		current = "target one and target two"
		self.assertEqual(
			detector.findNewMatchingLines(previous, current, "target"),
			[(0, "target one and target two")],
		)

	def test_interactive_line_rewrite_is_detected(self):
		previous = "Progress: 10%\nStatus: waiting"
		current = "Progress: 20%\nStatus: TARGET ready"
		self.assertEqual(
			detector.findChangedMatchingLines(previous, current, "target"),
			[(1, "Status: TARGET ready")],
		)

	def test_unchanged_existing_match_is_not_retriggered_by_other_rewrite(self):
		previous = "TARGET already seen\nProgress: 10%"
		current = "TARGET already seen\nProgress: 20%"
		self.assertEqual(
			detector.findChangedMatchingLines(previous, current, "target"),
			[],
		)

	def test_stream_detects_keyword_split_across_notifications(self):
		matches, pending = detector.findStreamMatchingLines("", "a", "auc")
		self.assertEqual(matches, [])
		self.assertEqual(pending, "a")

		matches, pending = detector.findStreamMatchingLines(
			pending,
			"uc\r\nnext",
			"auc",
		)
		self.assertEqual(matches, ["auc"])
		self.assertEqual(pending, "next")

	def test_stream_keeps_all_matching_lines_from_fast_output(self):
		matches, pending = detector.findStreamMatchingLines(
			"",
			"att\naub\nauc\naud\n",
			"auc",
		)
		self.assertEqual(matches, ["auc"])
		self.assertEqual(pending, "")

	def test_stream_detection_ignores_ansi_formatting(self):
		matches, pending = detector.findStreamMatchingLines(
			"",
			"\x1b[31mtarget\x1b[0m\n",
			"target",
		)
		self.assertEqual(matches, ["target"])
		self.assertEqual(pending, "")

	def test_stream_has_no_terminal_history_line_limit(self):
		output = "".join(
			"generic target line\n" if index == 25 else f"line {index}\n"
			for index in range(20000)
		)
		pending = ""
		matches = []
		for offset in range(0, len(output), 137):
			found, pending = detector.findStreamMatchingLines(
				pending,
				output[offset:offset + 137],
				"target",
			)
			matches.extend(found)

		self.assertEqual(matches, ["generic target line"])
		self.assertEqual(pending, "")

	def test_appended_interactive_output_is_detected(self):
		previous = "tool running"
		current = "tool running\nTARGET completed"
		self.assertEqual(
			detector.findChangedMatchingLines(previous, current, "target"),
			[(1, "TARGET completed")],
		)


if __name__ == "__main__":
	unittest.main()
