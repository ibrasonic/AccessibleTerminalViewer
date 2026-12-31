from pathlib import Path
import ast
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
SEARCH_DIALOG_PATH = (
	ROOT
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "searchDialog.py"
)


class ResponsivenessTests(unittest.TestCase):
	def test_dialogs_are_modeless(self):
		source = DIALOG_PATH.read_text(encoding="utf-8")
		self.assertNotIn("ShowModal(", source)
		self.assertIn("dialog.Show()", source)
		searchSource = SEARCH_DIALOG_PATH.read_text(encoding="utf-8")
		self.assertNotIn("ShowModal(", searchSource)
		self.assertIn("dialog.Show()", searchSource)

	def test_ctrl_f_search_is_scoped_to_terminal_viewer(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn('gesture="kb:control+f"', source)
		self.assertIn("context = self._getActiveViewerSearchContext()", source)
		self.assertIn("if context is None:", source)
		self.assertIn("gesture.send()", source)
		self.assertIn("showSearchDialog(", source)

	def test_search_result_moves_in_original_viewer(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn("def _moveBrowseCursorToSearchMatch(", source)
		self.assertIn('context["viewerObject"]', source)
		self.assertIn('match["lineOccurrence"]', source)
		self.assertIn('match["keywordOccurrence"]', source)
		self.assertNotIn("_startSearchResultsDocumentBuild", source)
		self.assertNotIn("_buildSearchResultsDocument", source)

	def test_viewer_and_monitoring_have_independent_gestures(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn('gesture="kb:nvda+shift+v"', source)
		self.assertIn('gesture="kb:nvda+shift+m"', source)
		self.assertNotIn("getLastScriptRepeatCount", source)
		self.assertNotIn("_viewerTimer", source)
		self.assertNotIn("_DOUBLE_PRESS_GRACE_MS", source)

	def test_viewer_and_monitoring_serialize_terminal_provider_reads(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn("self._terminalReadLock = threading.Lock()", source)
		self.assertEqual(
			source.count("_readTerminalText(provider, self._terminalReadLock)"),
			2,
		)

	def test_opening_viewer_does_not_change_monitoring_state(self):
		tree = ast.parse(PLUGIN_PATH.read_text(encoding="utf-8"))
		plugin = next(
			node
			for node in tree.body
			if isinstance(node, ast.ClassDef) and node.name == "GlobalPlugin"
		)
		viewerScript = next(
			node
			for node in plugin.body
			if isinstance(node, ast.FunctionDef)
			and node.name == "script_openTerminalVirtualView"
		)
		calledMethods = {
			node.func.attr
			for node in ast.walk(viewerScript)
			if isinstance(node, ast.Call)
			and isinstance(node.func, ast.Attribute)
		}

		self.assertIn("_openViewer", calledMethods)
		self.assertNotIn("_stopMonitoring", calledMethods)
		self.assertNotIn("_configureMonitoring", calledMethods)

	def test_monitoring_uses_coalesced_background_snapshots(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn("AccessibleTerminalViewerMonitorSnapshot", source)
		self.assertIn('if monitor["snapshotRunning"]:', source)
		self.assertIn('monitor["snapshotPending"] = True', source)
		self.assertIn("findChangedMatchingLines(", source)
		self.assertNotIn("_readFromCursor(", source)

	def test_monitoring_consumes_live_terminal_notifications(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn("def event_UIA_notification(", source)
		self.assertIn("_sameTerminalContext(monitor", source)
		self.assertIn('monitor["usesLiveOutput"] = True', source)
		self.assertIn("self._handleLiveOutput(monitor, displayString)", source)
		self.assertIn("findStreamMatchingLines(", source)

	def test_text_change_detection_is_short_throttled_not_debounced(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn("_MONITOR_EVENT_INTERVAL_MS = 25", source)
		self.assertIn("if self._monitor and self._monitorEventTimer is None:", source)
		self.assertNotIn("_scheduleMonitorCheck(250)", source)

	def test_result_focus_moves_nvda_browse_cursor(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn("class DetectionResultLink:", source)
		self.assertIn("chooseNVDAObjectOverlayClasses", source)
		self.assertIn("targetGetter(targetId)", source)
		self.assertIn("def _applyBrowseCursorPosition(", source)
		self.assertIn("info.updateCaret()", source)
		self.assertIn("treeInterceptor._set_selection(info)", source)
		self.assertEqual(
			source.count("_applyBrowseCursorPosition(treeInterceptor, info)"),
			3,
		)

	def test_cmd_monitoring_recovers_disconnected_provider(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn("self._recoverMonitorProvider(monitor)", source)
		self.assertIn("Recovered disconnected terminal text provider", source)

	def test_closed_or_different_terminal_discards_previous_results(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn("def _monitorTargetIsAlive(", source)
		self.assertIn("winUser.isWindow(windowHandle)", source)
		self.assertIn("self._stopMonitoring(showResults=False)", source)
		self.assertIn("def event_foreground(", source)

	def test_git_bash_mintty_provider_is_supported(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertGreaterEqual(source.count('"mintty",'), 3)
		self.assertIn("Windows Terminal, and Git Bash.", source)
		self.assertIn("class MinttyLiveOutput:", source)
		self.assertIn("def _reportNewLines(self, lines):", source)
		self.assertIn("plugin._handleLiveOutputLines(self, lines)", source)
		self.assertIn("clsList.insert(0, MinttyLiveOutput)", source)

	def test_mintty_logging_uses_cancellable_window_messages(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn("watchdog.cancellableSendMessage(", source)
		self.assertIn("timeout=2000", source)
		self.assertIn("_WM_SYSCOMMAND = 0x0112", source)
		self.assertNotIn("winUser.WM_SYSCOMMAND", source)
		self.assertNotIn("winUser.sendMessage(", source)

	def test_git_bash_monitoring_uses_incremental_secure_logs(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn("ensureMinttyLoggingConfiguration()", source)
		self.assertIn("self._minttyLoggingConfigured = True", source)
		self.assertNotIn("_minttyPidsRequiringRestart", source)
		self.assertNotIn("Git Bash monitoring was configured. Close this Git Bash window", source)
		self.assertIn("AccessibleTerminalViewerMinttyLogReader", source)
		self.assertIn("findMinttyLogPaths()", source)
		self.assertIn("readMinttyLog(", source)
		self.assertIn("_MINTTY_TOGGLE_LOGGING_COMMAND", source)
		self.assertIn("self._stopMinttyLogging(monitor)", source)
		self.assertIn("self._minttyLogSessions", source)
		self.assertIn("minttyLogPath.stat().st_size", source)
		self.assertIn("self._rememberMinttyLogSession(", source)


if __name__ == "__main__":
	unittest.main()
