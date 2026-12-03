from pathlib import Path
import unittest


ROOT = Path(__file__).parents[1]
PLUGIN_PATH = (
	ROOT
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "__init__.py"
)
DIALOG_PATH = (
	ROOT
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "monitorDialog.py"
)


class ResponsivenessTests(unittest.TestCase):
	def test_dialogs_are_modeless(self):
		source = DIALOG_PATH.read_text(encoding="utf-8")
		self.assertNotIn("ShowModal(", source)
		self.assertIn("dialog.Show()", source)

	def test_result_dialog_has_list_and_content_panes(self):
		source = DIALOG_PATH.read_text(encoding="utf-8")
		self.assertIn("wx.ListBox(", source)
		self.assertIn("wx.TextCtrl(", source)
		self.assertIn("self.terminalContent.SetSelection(", source)
		self.assertIn("self.terminalContent.SetFocus()", source)

	def test_double_press_delay_uses_nvda_configuration(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn('config.conf["keyboard"]["multiPressTimeout"]', source)
		self.assertIn("_DOUBLE_PRESS_GRACE_MS", source)

	def test_monitoring_uses_incremental_cursor(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn("_readFromCursor(", source)
		self.assertNotIn('text = _getText(monitor["provider"])', source)


if __name__ == "__main__":
	unittest.main()
