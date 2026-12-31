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

	def test_viewer_and_monitoring_have_immediate_separate_gestures(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn('gesture="kb:nvda+shift+v"', source)
		self.assertIn('gesture="kb:nvda+shift+m"', source)
		self.assertNotIn("getLastScriptRepeatCount", source)
		self.assertNotIn("_viewerTimer", source)
		self.assertNotIn("_DOUBLE_PRESS_GRACE_MS", source)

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
		self.assertIn("info.updateCaret()", source)
		self.assertIn("treeInterceptor._set_selection(info)", source)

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
		self.assertIn("Windows Terminal, Git Bash, and the VS Code integrated terminal.", source)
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

	def test_vscode_terminal_capture_uses_official_accessible_buffer(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn('"xterm-accessibility-tree"', source)
		self.assertIn('fromName("alt+f2").send()', source)
		self.assertIn('fromName("escape").send()', source)
		self.assertNotIn("AccessibleTerminalViewerVSCodeCapture", source)
		self.assertNotIn("def _captureVsCodeAccessibleViewWorker", source)
		self.assertIn("def event_gainFocus(", source)
		self.assertIn("self._captureVsCodeAccessibleView(obj, onCaptured)", source)
		self.assertIn("UIAHandler.handler.MTAThreadQueue.put_nowait(", source)
		self.assertIn("UIA_ValueValuePropertyId", source)
		self.assertNotIn("IAccessibleTextObject", source)
		self.assertIn("def event_liveRegionChange(", source)
		self.assertIn("Monitoring live VS Code integrated terminal output", source)


if __name__ == "__main__":
	unittest.main()
