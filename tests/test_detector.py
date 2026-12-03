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


if __name__ == "__main__":
	unittest.main()
