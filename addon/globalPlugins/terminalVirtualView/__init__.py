# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

from collections import deque
import codecs
import os
import re
import threading
import weakref

import addonHandler
import api
import comtypes
import controlTypes
import core
import globalPluginHandler
import globalVars
import keyboardHandler
from logHandler import log
import scriptHandler
import textInfos
import ui
import UIAHandler
import watchdog
import winUser
import wx

from .detector import findChangedMatchingLines, findStreamMatchingLines
from .monitorDialog import (
	LIFETIME_CONTINUOUS,
	showMonitorDialog,
)
from .minttyLogging import (
	cleanupLogs as cleanupMinttyLogs,
	ensureConfiguration as ensureMinttyLoggingConfiguration,
	findLogPaths as findMinttyLogPaths,
	readAppended as readMinttyLog,
)
from .semantic import buildDocument, buildResultsDocument
from .sounds import SoundPlayer
from .updater import UpdateManager

addonHandler.initTranslation()

try:
	from globalCommands import SCRCAT_TEXTREVIEW
except ImportError:
	SCRCAT_TEXTREVIEW = None


_TERMINAL_APP_NAMES = {
	"cmd",
	"conhost",
	"mintty",
	"openconsole",
	"powershell",
	"pwsh",
	"windowsterminal",
}
_VSCODE_APP_NAMES = {
	"code",
	"code - insiders",
	"vscodium",
}
_TERMINAL_WINDOW_CLASSES = {
	"consolewindowclass",
	"mintty",
	"termcontrol",
	"cascadiahostingwindow",
}
_MAX_OBJECTS_TO_SEARCH = 100
_TERMINAL_TEXT_WINDOW_CLASSES = {
	"consolewindowclass",
	"mintty",
	"termcontrol",
}
_ADDON_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
_SOUND_DIRECTORY = os.path.join(_ADDON_ROOT, "sounds")
_MONITOR_FALLBACK_INTERVAL_MS = 5000
_MONITOR_EVENT_INTERVAL_MS = 25
_MINTTY_LOG_INTERVAL_MS = 50
_VSCODE_ACCESSIBLE_VIEW_RETRY_MS = 100
_VSCODE_ACCESSIBLE_VIEW_MAX_RETRIES = 20
_WM_SYSCOMMAND = 0x0112
_MINTTY_TOGGLE_LOGGING_COMMAND = 0x01F0
_RESULT_TARGET_NAME_PREFIX = "AccessibleTerminalViewer result "
_RESULT_TARGET_ID = re.compile(r"(?:#|^)(detectedResult\d+)$")
_activePluginRef = None


def _objectIdentity(obj):
	appModule = getattr(obj, "appModule", None)
	appName = (getattr(appModule, "appName", "") or "").lower()
	windowClassName = (getattr(obj, "windowClassName", "") or "").lower()
	return appName, windowClassName


def _ia2ClassNames(obj):
	try:
		attributes = obj.IA2Attributes
	except (AttributeError, LookupError, RuntimeError, comtypes.COMError):
		return set()
	className = attributes.get("class", "") if attributes else ""
	return set(className.split())


def _isVsCodeObject(obj):
	appName, _windowClassName = _objectIdentity(obj)
	return appName in _VSCODE_APP_NAMES


def _isVsCodeTerminalObject(obj):
	current = obj
	for _index in range(8):
		if current is None:
			break
		classes = _ia2ClassNames(current)
		if (
			"xterm-helper-textarea" in classes
			or "xterm-accessibility" in classes
			or "xterm-accessibility-tree" in classes
		):
			return _isVsCodeObject(current) or _isVsCodeObject(obj)
		current = getattr(current, "parent", None)
	if not _isVsCodeObject(obj):
		return False
	name = getattr(obj, "name", "") or ""
	return (
		getattr(obj, "role", None) == controlTypes.Role.EDITABLETEXT
		and name.lower().startswith("terminal ")
	)


def _isVsCodeAccessibleViewObject(obj):
	if not _isVsCodeObject(obj):
		return False
	current = obj
	for _index in range(8):
		if current is None:
			break
		if "accessible-view" in _ia2ClassNames(current):
			return True
		name = (getattr(current, "name", "") or "").lower()
		if name == "accessible view" or name.startswith("accessible view,"):
			return True
		current = getattr(current, "parent", None)
	return False


def _isTerminalObject(obj):
	appName, windowClassName = _objectIdentity(obj)
	return (
		appName in _TERMINAL_APP_NAMES
		or windowClassName in _TERMINAL_WINDOW_CLASSES
		or _isVsCodeTerminalObject(obj)
	)


def _topLevelWindowHandle(obj):
	handle = getattr(obj, "windowHandle", None)
	if not handle:
		return None
	return winUser.getAncestor(handle, winUser.GA_ROOT) or handle


def _sameTerminalContext(provider, obj):
	if obj is provider:
		return True
	if _isVsCodeTerminalObject(provider):
		if not _isVsCodeTerminalObject(obj):
			return False
		providerRoot = _topLevelWindowHandle(provider)
		objectRoot = _topLevelWindowHandle(obj)
		return bool(providerRoot and providerRoot == objectRoot)
	providerHandle = getattr(provider, "windowHandle", None)
	objectHandle = getattr(obj, "windowHandle", None)
	if providerHandle and providerHandle == objectHandle:
		return True
	providerAppName, _ = _objectIdentity(provider)
	objectAppName, _ = _objectIdentity(obj)
	providerProcess = getattr(provider, "processID", None)
	objectProcess = getattr(obj, "processID", None)
	if (
		providerAppName == "mintty"
		and objectAppName == "mintty"
		and providerProcess is not None
		and providerProcess == objectProcess
	):
		return True
	providerRoot = _topLevelWindowHandle(provider)
	objectRoot = _topLevelWindowHandle(obj)
	if providerRoot and objectRoot:
		return providerRoot == objectRoot
	return (
		bool(providerAppName)
		and providerAppName == objectAppName
		and providerProcess is not None
		and providerProcess == objectProcess
		and _isTerminalObject(obj)
	)


def _monitorTargetIsAlive(monitor):
	windowHandle = monitor.get("rootWindowHandle") or monitor.get("windowHandle")
	return windowHandle is None or winUser.isWindow(windowHandle)


def _iterDescendants(root):
	queue = deque([root])
	seen = set()
	while queue and len(seen) < _MAX_OBJECTS_TO_SEARCH:
		obj = queue.popleft()
		identity = id(obj)
		if identity in seen:
			continue
		seen.add(identity)
		yield obj
		child = getattr(obj, "simpleFirstChild", None)
		while child:
			queue.append(child)
			child = getattr(child, "simpleNext", None)


def _getText(obj):
	if _isVsCodeTerminalObject(obj):
		rows = [
			(getattr(descendant, "name", "") or "").rstrip()
			for descendant in _iterDescendants(obj)
			if getattr(descendant, "role", None) == controlTypes.Role.ROW
		]
		if any(rows):
			return "\n".join(rows).rstrip()
	try:
		try:
			info = obj.makeTextInfo(textInfos.POSITION_ALL)
		except (AttributeError, LookupError, NotImplementedError, RuntimeError):
			info = obj.makeTextInfo(textInfos.POSITION_FIRST)
			info.expand(textInfos.UNIT_STORY)
		text = getattr(info, "clipboardText", None)
		if text is None:
			text = info.text
	except (AttributeError, NotImplementedError, RuntimeError):
		log.debugWarning("Terminal object does not expose readable text", exc_info=True)
		return ""
	except Exception:
		log.error("Failed to retrieve text from a terminal object", exc_info=True)
		return ""
	return (text or "").replace("\0", " ").rstrip()


def _findTerminalProvider():
	focus = api.getFocusObject()
	foreground = api.getForegroundObject()
	ancestors = list(api.getFocusAncestors())
	context = [focus, *reversed(ancestors), foreground]
	if not any(_isTerminalObject(obj) for obj in context):
		return None, None

	seen = set()
	candidates = []
	if any(_isVsCodeTerminalObject(obj) for obj in context):
		for root in [*reversed(ancestors), foreground]:
			for obj in _iterDescendants(root):
				if (
					"xterm-accessibility-tree" in _ia2ClassNames(obj)
					and id(obj) not in seen
				):
					seen.add(id(obj))
					candidates.append(obj)
					break
			if candidates:
				break
		if not candidates:
			candidates.append(focus)
	for obj in context:
		_, windowClassName = _objectIdentity(obj)
		if windowClassName in _TERMINAL_TEXT_WINDOW_CLASSES and id(obj) not in seen:
			seen.add(id(obj))
			candidates.append(obj)
	if not candidates:
		for obj in _iterDescendants(foreground):
			_, windowClassName = _objectIdentity(obj)
			if windowClassName in _TERMINAL_TEXT_WINDOW_CLASSES and id(obj) not in seen:
				seen.add(id(obj))
				candidates.append(obj)
				break
	if not candidates:
		for obj in context:
			if _isTerminalObject(obj) and id(obj) not in seen:
				seen.add(id(obj))
				candidates.append(obj)

	title = getattr(foreground, "name", None) or _("Terminal")
	return candidates[0] if candidates else None, title


def _resultTargetIdFromLink(obj):
	for attributeName in ("data-atv-result-target", "aria-controls"):
		try:
			targetId = obj.HTMLAttributes[attributeName]
		except (AttributeError, LookupError, RuntimeError, comtypes.COMError):
			targetId = None
		if targetId:
			return targetId
	try:
		targetId = obj.ariaProperties.get("controls")
	except (AttributeError, RuntimeError, comtypes.COMError):
		targetId = None
	if targetId:
		return targetId
	try:
		candidates = (obj.HTMLNode.hash, obj.value)
	except (AttributeError, RuntimeError, comtypes.COMError):
		candidates = (getattr(obj, "value", None),)
	for candidate in candidates:
		if not candidate:
			continue
		match = _RESULT_TARGET_ID.search(str(candidate))
		if match:
			return match.group(1)
	return None


def _moveBrowseCursorToAnchor(link, targetId):
	treeInterceptor = getattr(link, "treeInterceptor", None)
	if treeInterceptor is None:
		log.error("Detected result link has no browse mode tree interceptor")
		return
	try:
		target = None
		targetGetter = getattr(treeInterceptor, "_getNVDAObjectByAnchorName", None)
		if targetGetter:
			target = targetGetter(targetId)
		if target is not None:
			info = treeInterceptor.makeTextInfo(target)
		else:
			resultNumber = int(targetId.removeprefix("detectedResult")) + 1
			info = treeInterceptor.makeTextInfo(textInfos.POSITION_FIRST)
			if not info.find(f"{_RESULT_TARGET_NAME_PREFIX}{resultNumber}"):
				raise LookupError(f"Unable to find {targetId} in the browse document")
		info.collapse()
		info.updateCaret()
		treeInterceptor._set_selection(info)
		log.info("Moved browse cursor to %s", targetId)
	except Exception:
		log.error("Unable to move the browse cursor to a detected result", exc_info=True)


class DetectionResultLink:
	def doAction(self, index=None):
		result = super().doAction(index)
		targetId = getattr(self, "_accessibleTerminalViewerTargetId", None)
		if targetId:
			core.callLater(0, _moveBrowseCursorToAnchor, self, targetId)
		return result


class MinttyLiveOutput:
	def _reportNewLines(self, lines):
		lines = list(lines)
		super()._reportNewLines(lines)
		plugin = _activePluginRef() if _activePluginRef else None
		if plugin and lines:
			plugin._handleLiveOutputLines(self, lines)


def _trustedHtml(html):
	return html


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
	scriptCategory = SCRCAT_TEXTREVIEW

	def __init__(self, *args, **kwargs):
		global _activePluginRef
		super().__init__(*args, **kwargs)
		_activePluginRef = weakref.ref(self)
		self._updateManager = UpdateManager()
		self._soundPlayer = SoundPlayer(_SOUND_DIRECTORY)
		self._capturing = False
		self._buildingView = False
		self._monitorTimer = None
		self._monitorEventTimer = None
		self._vsCodeCaptureTimer = None
		self._vsCodeCaptureRequest = None
		self._monitor = None
		self._monitorDialog = None
		self._minttyLogSessions = {}
		self._minttyLoggingConfigured = False
		try:
			ensureMinttyLoggingConfiguration()
			self._minttyLoggingConfigured = True
		except Exception:
			log.error("Unable to configure secure Git Bash logging", exc_info=True)
		try:
			cleanupMinttyLogs()
		except Exception:
			log.error("Unable to clean secure Git Bash monitoring logs", exc_info=True)
		self._updateTimer = core.callLater(
			10000,
			self._updateManager.check,
			automatic=True,
		)

	def terminate(self):
		global _activePluginRef
		self._stopTimer("_monitorTimer")
		self._stopTimer("_monitorEventTimer")
		self._stopTimer("_vsCodeCaptureTimer")
		self._vsCodeCaptureRequest = None
		self._stopMonitoring(showResults=False)
		try:
			cleanupMinttyLogs()
		except Exception:
			log.error("Unable to clean secure Git Bash monitoring logs", exc_info=True)
		self._minttyLogSessions.clear()
		for attributeName in ("_monitorDialog",):
			dialog = getattr(self, attributeName, None)
			if dialog:
				dialog.Destroy()
				setattr(self, attributeName, None)
		self._soundPlayer.terminate()
		if _activePluginRef and _activePluginRef() is self:
			_activePluginRef = None
		super().terminate()

	@scriptHandler.script(
		# Translators: Description of the command that opens terminal content.
		description=_("Open terminal content as a structured virtual document"),
		gesture="kb:nvda+shift+v",
	)
	def script_openTerminalVirtualView(self, gesture):
		self._cleanupDeadMinttyLogSessions()
		self._openViewer()

	@scriptHandler.script(
		# Translators: Description of the command that starts or stops terminal monitoring.
		description=_("Start or stop monitoring terminal output"),
		gesture="kb:nvda+shift+m",
	)
	def script_monitorTerminalOutput(self, gesture):
		self._cleanupDeadMinttyLogSessions()
		if not self._monitor:
			self._configureMonitoring()
			return
		provider, _title = _findTerminalProvider()
		if (
			_monitorTargetIsAlive(self._monitor)
			and provider is not None
			and _sameTerminalContext(self._monitor["provider"], provider)
		):
			self._stopMonitoring(showResults=True)
			return
		self._stopMonitoring(showResults=False)
		self._configureMonitoring()

	def _openViewer(self):
		provider, title = _findTerminalProvider()
		if provider is None:
			ui.message(
				_("AccessibleTerminalViewer is available only in Command Prompt, PowerShell, Windows Terminal, Git Bash, and the VS Code integrated terminal."),
			)
			return
		self._captureAndOpen(provider, title)

	def _captureAndOpen(self, provider, title, detectedLine=None):
		self._captureText(
			provider,
			lambda text: self._startDocumentBuild(
				text,
				title,
				detectedLine=detectedLine,
			),
		)

	def _captureText(self, provider, onCaptured):
		if self._capturing:
			ui.message(_("Terminal content is already being captured."))
			return False
		self._capturing = True
		self._soundPlayer.play("AnalyzingSound.mp3")
		if _isVsCodeTerminalObject(provider):
			return self._startVsCodeAccessibleViewCapture(provider, onCaptured)
		threading.Thread(
			target=self._captureWorker,
			args=(provider, onCaptured),
			name="AccessibleTerminalViewerCapture",
			daemon=True,
		).start()
		return True

	def _startVsCodeAccessibleViewCapture(self, provider, onCaptured):
		self._vsCodeCaptureRequest = (provider, onCaptured)
		try:
			keyboardHandler.KeyboardInputGesture.fromName("alt+f2").send()
		except Exception:
			log.error("Unable to open the VS Code terminal accessible buffer", exc_info=True)
			self._vsCodeCaptureRequest = None
			self._capturing = False
			ui.message(_("The VS Code terminal buffer could not be opened."))
			return False
		if self._vsCodeCaptureRequest is None:
			return True
		self._vsCodeCaptureTimer = core.callLater(
			_VSCODE_ACCESSIBLE_VIEW_RETRY_MS,
			self._findVsCodeAccessibleView,
			provider,
			onCaptured,
			0,
		)
		return True

	def _findVsCodeAccessibleView(self, provider, onCaptured, retryCount):
		self._vsCodeCaptureTimer = None
		if self._vsCodeCaptureRequest is None:
			return
		focus = api.getFocusObject()
		ancestors = list(api.getFocusAncestors())
		accessibleView = next(
			(
				obj
				for obj in [focus, *reversed(ancestors)]
				if _isVsCodeAccessibleViewObject(obj)
			),
			None,
		)
		if accessibleView is None:
			if retryCount < _VSCODE_ACCESSIBLE_VIEW_MAX_RETRIES:
				self._vsCodeCaptureTimer = core.callLater(
					_VSCODE_ACCESSIBLE_VIEW_RETRY_MS,
					self._findVsCodeAccessibleView,
					provider,
					onCaptured,
					retryCount + 1,
				)
				return
			self._capturing = False
			self._vsCodeCaptureRequest = None
			try:
				keyboardHandler.KeyboardInputGesture.fromName("escape").send()
			except Exception:
				log.error("Unable to dismiss the unavailable VS Code terminal buffer", exc_info=True)
			ui.message(_("The VS Code terminal buffer did not become available."))
			return
		self._captureVsCodeAccessibleView(accessibleView, onCaptured)

	def _captureVsCodeAccessibleView(self, accessibleView, onCaptured):
		self._stopTimer("_vsCodeCaptureTimer")
		self._vsCodeCaptureRequest = None
		UIAHandler.handler.MTAThreadQueue.put_nowait(
			lambda: self._captureVsCodeUIAValue(onCaptured),
		)

	def _captureVsCodeUIAValue(self, onCaptured):
		try:
			element = UIAHandler.handler.clientObject.GetFocusedElement()
			text = element.getCurrentPropertyValue(
				UIAHandler.UIA.UIA_ValueValuePropertyId,
			)
			if not isinstance(text, str):
				text = ""
		except Exception:
			log.error(
				"Unable to capture the VS Code terminal buffer through UI Automation",
				exc_info=True,
			)
			text = ""
		wx.CallAfter(self._captureVsCodeUIAValueFinished, text, onCaptured)

	def _captureVsCodeUIAValueFinished(self, text, onCaptured):
		try:
			keyboardHandler.KeyboardInputGesture.fromName("escape").send()
		except Exception:
			log.error("Unable to close the VS Code terminal accessible buffer", exc_info=True)
		self._captureFinished(text, onCaptured)

	def _captureWorker(self, provider, onCaptured):
		try:
			comtypes.CoInitialize()
			try:
				text = _getText(provider)
			finally:
				comtypes.CoUninitialize()
		except Exception:
			log.error("Unable to capture terminal content in the background", exc_info=True)
			text = ""
		wx.CallAfter(self._captureFinished, text, onCaptured)

	def _captureFinished(self, text, onCaptured):
		self._capturing = False
		if not text:
			ui.message(_("No terminal text is available."))
			return
		onCaptured(text)

	def _startDocumentBuild(self, text, title, detectedLine=None):
		if self._buildingView:
			ui.message(_("The terminal virtual document is still being prepared."))
			return False
		self._buildingView = True
		threading.Thread(
			target=self._buildDocument,
			args=(text, title, detectedLine),
			name="AccessibleTerminalViewerDocumentBuilder",
			daemon=True,
		).start()
		return True

	def _buildDocument(self, text, title, detectedLine):
		try:
			document = buildDocument(text, title, detectedLine=detectedLine)
		except Exception:
			log.error("Unable to build the terminal virtual document", exc_info=True)
			wx.CallAfter(self._documentBuildFailed)
			return
		wx.CallAfter(self._showDocument, document, title)

	def _documentBuildFailed(self):
		self._buildingView = False
		ui.message(_("The terminal virtual document could not be created."))

	def _showDocument(self, document, title):
		self._buildingView = False
		self._soundPlayer.play("ViewerSound.mp3")
		ui.browseableMessage(
			message=document,
			title=_("AccessibleTerminalViewer: {title}").format(title=title),
			isHtml=True,
			closeButton=True,
			copyButton=True,
			sanitizeHtmlFunc=_trustedHtml,
		)

	def _configureMonitoring(self):
		if self._monitorDialog:
			self._monitorDialog.Raise()
			return
		provider, title = _findTerminalProvider()
		if provider is None:
			ui.message(
				_("Start monitoring from Command Prompt, PowerShell, Windows Terminal, Git Bash, or the VS Code integrated terminal."),
			)
			return
		self._monitorDialog = showMonitorDialog(
			lambda options: self._startMonitoring(provider, title, options),
			self._monitorDialogClosed,
		)

	def _monitorDialogClosed(self):
		self._monitorDialog = None

	def _startMonitoring(self, provider, title, options):
		self._monitorDialog = None
		appName, _windowClassName = _objectIdentity(provider)
		isMintty = appName == "mintty"
		processID = None
		if isMintty:
			if not self._minttyLoggingConfigured:
				try:
					ensureMinttyLoggingConfiguration()
					self._minttyLoggingConfigured = True
				except Exception:
					log.error("Unable to configure secure Git Bash logging", exc_info=True)
					ui.message(_("Git Bash logging could not be configured."))
					return
			processID = getattr(provider, "processID", None)
			if not processID:
				ui.message(_("Git Bash monitoring could not identify the terminal process."))
				return
		rootWindowHandle = _topLevelWindowHandle(provider)
		minttyLogPath = None
		minttyLogOffset = 0
		if isMintty:
			minttyLogPath = self._getMinttySessionLogPath(
				processID,
				rootWindowHandle,
			)
			if minttyLogPath is not None:
				minttyLogOffset = minttyLogPath.stat().st_size
		monitor = {
			"provider": provider,
			"windowHandle": getattr(provider, "windowHandle", None),
			"rootWindowHandle": rootWindowHandle,
			"processID": processID,
			"title": title,
			"keyword": options["keyword"],
			"lifetime": options["lifetime"],
			"showAutomatically": options["showAutomatically"],
			"automaticViewShown": False,
			"snapshotText": None,
			"snapshotRunning": False,
			"snapshotPending": False,
			"baselineText": None,
			"liveOutputChunks": [],
			"liveOutputPendingLine": "",
			"usesLiveOutput": False,
			"usesMinttyLog": isMintty,
			"minttyLogPath": minttyLogPath,
			"minttyLogOffset": minttyLogOffset,
			"minttyExistingLogPaths": set(),
			"minttyLogDecoder": (
				codecs.getincrementaldecoder("utf-8")(errors="replace")
				if isMintty
				else None
			),
			"minttyLogReadRunning": False,
			"minttyLogMissingChecks": 0,
			"minttyLoggingEnabled": False,
			"stopping": False,
			"results": [],
		}
		self._monitor = monitor
		if isMintty and not self._startMinttyLogging(monitor):
			self._monitor = None
			return
		self._startMonitorSnapshot(monitor)

	def _scheduleMonitorFallback(self):
		if self._monitor and self._monitorTimer is None:
			interval = (
				_MINTTY_LOG_INTERVAL_MS
				if self._monitor["usesMinttyLog"]
				else _MONITOR_FALLBACK_INTERVAL_MS
			)
			self._monitorTimer = core.callLater(
				interval,
				self._runFallbackMonitorCheck,
			)

	def _runFallbackMonitorCheck(self):
		self._monitorTimer = None
		if self._monitor and self._monitor["usesMinttyLog"]:
			self._startMinttyLogRead(self._monitor)
			return
		if self._monitor and self._monitor["usesLiveOutput"]:
			self._scheduleMonitorFallback()
			return
		self._checkMonitor()

	def _scheduleMonitorEventCheck(self):
		if self._monitor and self._monitorEventTimer is None:
			self._monitorEventTimer = core.callLater(
				_MONITOR_EVENT_INTERVAL_MS,
				self._runMonitorEventCheck,
			)

	def _runMonitorEventCheck(self):
		self._monitorEventTimer = None
		self._checkMonitor()

	def _checkMonitor(self):
		monitor = self._monitor
		if not monitor:
			return
		if not _monitorTargetIsAlive(monitor):
			self._stopMonitoring(showResults=False)
			return
		self._startMonitorSnapshot(monitor)

	def _startMonitorSnapshot(self, monitor):
		if self._monitor is not monitor:
			return
		if monitor["snapshotRunning"]:
			monitor["snapshotPending"] = True
			return
		monitor["snapshotRunning"] = True
		threading.Thread(
			target=self._monitorSnapshotWorker,
			args=(monitor, monitor["provider"]),
			name="AccessibleTerminalViewerMonitorSnapshot",
			daemon=True,
		).start()

	def _monitorSnapshotWorker(self, monitor, provider):
		try:
				comtypes.CoInitialize()
				try:
					text = _getText(provider)
				finally:
					comtypes.CoUninitialize()
		except Exception:
				log.error("Unable to capture terminal monitoring snapshot", exc_info=True)
				text = ""
		wx.CallAfter(self._monitorSnapshotFinished, monitor, text)

	def _monitorSnapshotFinished(self, monitor, text):
		monitor["snapshotRunning"] = False
		if self._monitor is not monitor:
				return
		previousText = monitor["snapshotText"]
		if not text:
				if self._recoverMonitorProvider(monitor):
					monitor["snapshotPending"] = True
		elif previousText is None:
				monitor["snapshotText"] = text
				monitor["baselineText"] = text
				self._scheduleMonitorFallback()
				ui.message(
					_("Monitoring this terminal for: {keyword}").format(
						keyword=monitor["keyword"],
					),
				)
		else:
				matches = findChangedMatchingLines(
					previousText,
					text,
					monitor["keyword"],
				)
				monitor["snapshotText"] = text
				if matches:
					self._handleMonitorMatches(monitor, matches)
		if self._monitor is not monitor:
				return
		if monitor["snapshotPending"]:
				monitor["snapshotPending"] = False
				self._startMonitorSnapshot(monitor)
		else:
				self._scheduleMonitorFallback()

	def _handleMonitorMatches(self, monitor, matches):
		for lineIndex, line in matches:
				monitor["results"].append(
					{
						"line": line,
						"lineIndex": lineIndex,
					},
				)
		self._soundPlayer.play("DetectedSound.mp3")
		if (
				not monitor["stopping"]
				and
				monitor["showAutomatically"]
				and not monitor["automaticViewShown"]
		):
				monitor["automaticViewShown"] = True
				self._captureResults(
					monitor,
					autoFocusContent=True,
				)
		if not monitor["stopping"] and monitor["lifetime"] != LIFETIME_CONTINUOUS:
				self._stopMonitoring(showResults=False)

	def _cleanupDeadMinttyLogSessions(self):
		for processID, session in list(self._minttyLogSessions.items()):
				rootWindowHandle = session["rootWindowHandle"]
				logPath = session["path"]
				if (
					logPath.exists()
					and (
						rootWindowHandle is None
						or winUser.isWindow(rootWindowHandle)
					)
				):
					continue
				try:
					logPath.unlink(missing_ok=True)
				except OSError:
					log.error("Unable to remove a closed Git Bash session log", exc_info=True)
				del self._minttyLogSessions[processID]

	def _getMinttySessionLogPath(self, processID, rootWindowHandle):
		self._cleanupDeadMinttyLogSessions()
		session = self._minttyLogSessions.get(processID)
		if not session:
				return None
		if (
				session["rootWindowHandle"] is not None
				and rootWindowHandle is not None
				and session["rootWindowHandle"] != rootWindowHandle
		):
				try:
					session["path"].unlink(missing_ok=True)
				except OSError:
					log.error("Unable to remove a replaced Git Bash session log", exc_info=True)
				del self._minttyLogSessions[processID]
				return None
		return session["path"]

	def _findMinttyLogPath(self, monitor):
		if monitor["minttyLogPath"] is not None:
				return monitor["minttyLogPath"]
		logPaths = [
				path
				for path in findMinttyLogPaths()
				if path not in monitor["minttyExistingLogPaths"]
		]
		if len(logPaths) > 1:
				raise RuntimeError("Multiple Git Bash monitoring logs were created")
		return logPaths[0] if logPaths else None

	def _rememberMinttyLogSession(self, monitor, logPath):
		processID = monitor["processID"]
		if processID is None or logPath is None:
				return
		self._minttyLogSessions[processID] = {
				"path": logPath,
				"rootWindowHandle": monitor["rootWindowHandle"],
		}

	def _startMinttyLogging(self, monitor):
		try:
			preservedPaths = [
				session["path"]
				for session in self._minttyLogSessions.values()
			]
			cleanupMinttyLogs(exclude=preservedPaths)
			monitor["minttyExistingLogPaths"] = set(findMinttyLogPaths())
			watchdog.cancellableSendMessage(
				monitor["rootWindowHandle"] or monitor["windowHandle"],
				_WM_SYSCOMMAND,
				_MINTTY_TOGGLE_LOGGING_COMMAND,
				0,
				timeout=2000,
			)
		except Exception:
			log.error("Unable to enable secure Git Bash logging", exc_info=True)
			ui.message(_("Git Bash logging could not be started."))
			return False
		monitor["minttyLoggingEnabled"] = True
		monitor["usesLiveOutput"] = True
		log.info("Monitoring Git Bash through its secure per-session log")
		return True

	def _startMinttyLogRead(self, monitor):
		if self._monitor is not monitor:
			return
		if monitor["minttyLogReadRunning"]:
			return
		monitor["minttyLogReadRunning"] = True
		threading.Thread(
			target=self._minttyLogReadWorker,
			args=(monitor,),
			name="AccessibleTerminalViewerMinttyLogReader",
			daemon=True,
		).start()

	def _minttyLogReadWorker(self, monitor):
		try:
			logPath = self._findMinttyLogPath(monitor)
			if logPath is None:
				data = b""
				offset = monitor["minttyLogOffset"]
			else:
				data, offset = readMinttyLog(
					logPath,
					monitor["minttyLogOffset"],
				)
			error = None
		except Exception as caughtError:
			logPath = monitor["minttyLogPath"]
			data = b""
			offset = monitor["minttyLogOffset"]
			error = caughtError
		wx.CallAfter(
			self._minttyLogReadFinished,
			monitor,
			logPath,
			data,
			offset,
			error,
		)

	def _minttyLogReadFinished(self, monitor, logPath, data, offset, error):
		monitor["minttyLogReadRunning"] = False
		if self._monitor is not monitor:
			return
		if error:
			log.error(
				"Unable to read the Git Bash monitoring log",
				exc_info=(type(error), error, error.__traceback__),
			)
			ui.message(_("Git Bash monitoring stopped because its output log could not be read."))
			self._stopMonitoring(showResults=False)
			return
		if logPath is not None:
			monitor["minttyLogPath"] = logPath
			self._rememberMinttyLogSession(monitor, logPath)
		if logPath is not None and logPath.exists():
			monitor["minttyLogMissingChecks"] = 0
		else:
			monitor["minttyLogMissingChecks"] += 1
			if monitor["minttyLogMissingChecks"] >= 20:
				ui.message(
					_("Git Bash did not activate output logging. Close this Git Bash window, open a new one, and try again."),
				)
				self._stopMonitoring(showResults=False)
				return
		monitor["minttyLogOffset"] = offset
		if data:
			output = monitor["minttyLogDecoder"].decode(data)
			self._handleLiveOutput(monitor, output)
		if self._monitor is monitor:
			self._scheduleMonitorFallback()

	def _handleLiveOutput(self, monitor, output):
		if not output:
			return
		monitor["liveOutputChunks"].append(output)
		matches, pendingLine = findStreamMatchingLines(
			monitor["liveOutputPendingLine"],
			output,
			monitor["keyword"],
		)
		monitor["liveOutputPendingLine"] = pendingLine
		if matches:
			self._handleMonitorMatches(
				monitor,
				[(None, line) for line in matches],
			)

	def _recoverMonitorProvider(self, monitor):
		provider, title = _findTerminalProvider()
		if provider is None:
			return False
		windowHandle = getattr(provider, "windowHandle", None)
		if (
			monitor["windowHandle"] is not None
			and windowHandle != monitor["windowHandle"]
		):
			return False
		monitor["provider"] = provider
		monitor["windowHandle"] = windowHandle
		monitor["rootWindowHandle"] = _topLevelWindowHandle(provider)
		monitor["title"] = title
		log.info("Recovered disconnected terminal text provider")
		return True

	def _stopMonitoring(self, showResults):
		monitor = self._monitor
		if monitor and monitor["stopping"]:
			return
		if monitor:
			monitor["stopping"] = True
		self._stopTimer("_monitorTimer")
		self._stopTimer("_monitorEventTimer")
		if not monitor:
			return
		self._stopMinttyLogging(monitor)
		self._monitor = None
		if not showResults:
			return
		if not monitor["results"]:
			ui.message(_("Monitoring stopped. No matching terminal text was detected."))
			return
		self._captureResults(monitor, autoFocusContent=False)

	def _stopMinttyLogging(self, monitor):
		if not monitor["usesMinttyLog"]:
			return
		if monitor["minttyLoggingEnabled"] and _monitorTargetIsAlive(monitor):
			try:
				watchdog.cancellableSendMessage(
					monitor["rootWindowHandle"] or monitor["windowHandle"],
					_WM_SYSCOMMAND,
					_MINTTY_TOGGLE_LOGGING_COMMAND,
					0,
					timeout=2000,
				)
			except Exception:
				log.error("Unable to disable Git Bash logging", exc_info=True)
		monitor["minttyLoggingEnabled"] = False
		try:
			if monitor["minttyLogPath"] is None:
				monitor["minttyLogPath"] = self._findMinttyLogPath(monitor)
			if monitor["minttyLogPath"] is not None:
				data, offset = readMinttyLog(
					monitor["minttyLogPath"],
					monitor["minttyLogOffset"],
				)
				monitor["minttyLogOffset"] = offset
				if data:
					self._handleLiveOutput(
						monitor,
						monitor["minttyLogDecoder"].decode(data, final=True),
					)
				if _monitorTargetIsAlive(monitor):
					self._rememberMinttyLogSession(
						monitor,
						monitor["minttyLogPath"],
					)
				else:
					monitor["minttyLogPath"].unlink(missing_ok=True)
					self._minttyLogSessions.pop(
						monitor["processID"],
						None,
					)
		except Exception:
			log.error("Unable to finish or remove the Git Bash monitoring log", exc_info=True)

	def _captureResults(self, monitor, autoFocusContent):
		if monitor["liveOutputChunks"]:
			baselineText = monitor["baselineText"] or ""
			liveText = "".join(monitor["liveOutputChunks"])
			if baselineText and liveText and not baselineText.endswith(("\r", "\n")):
				baselineText += "\n"
			self._startResultsDocumentBuild(
				monitor,
				baselineText + liveText,
				autoFocusContent,
			)
			return
		self._captureText(
			monitor["provider"],
			lambda text: self._startResultsDocumentBuild(
				monitor,
				text,
				autoFocusContent,
			),
		)

	def _startResultsDocumentBuild(self, monitor, text, autoFocusContent):
		if self._buildingView:
			ui.message(_("The terminal virtual document is still being prepared."))
			return
		self._buildingView = True
		threading.Thread(
			target=self._buildResultsDocument,
			args=(monitor, text, autoFocusContent),
			name="AccessibleTerminalViewerResultsBuilder",
			daemon=True,
		).start()

	def _buildResultsDocument(self, monitor, text, autoFocusContent):
		try:
			document = buildResultsDocument(
				text,
				monitor["title"],
				monitor["results"],
				monitor["keyword"],
				autoFocus=autoFocusContent,
			)
		except Exception:
			log.error("Unable to build detected terminal results", exc_info=True)
			wx.CallAfter(self._documentBuildFailed)
			return
		wx.CallAfter(
			self._showDocument,
			document,
			_("Detected terminal results"),
		)

	def _stopTimer(self, attributeName):
		timer = getattr(self, attributeName, None)
		if timer:
			try:
				timer.Stop()
			except RuntimeError:
				pass
			setattr(self, attributeName, None)

	def event_gainFocus(self, obj, nextHandler):
		nextHandler()
		request = self._vsCodeCaptureRequest
		if request is None or not _isVsCodeAccessibleViewObject(obj):
			return
		_provider, onCaptured = request
		self._captureVsCodeAccessibleView(obj, onCaptured)

	def event_textChange(self, obj, nextHandler):
		nextHandler()
		monitor = self._monitor
		if not monitor:
			return
		if monitor["usesLiveOutput"]:
			return
		if _sameTerminalContext(monitor["provider"], obj):
			self._scheduleMonitorEventCheck()

	def event_liveRegionChange(self, obj, nextHandler):
		nextHandler()
		monitor = self._monitor
		if (
			not monitor
			or monitor["usesMinttyLog"]
			or not _isVsCodeTerminalObject(monitor["provider"])
			or not _sameTerminalContext(monitor["provider"], obj)
		):
			return
		output = (getattr(obj, "name", "") or "").strip()
		if not output:
			return
		if not monitor["usesLiveOutput"]:
			log.info("Monitoring live VS Code integrated terminal output")
			monitor["usesLiveOutput"] = True
		self._handleLiveOutput(monitor, f"{output}\n")

	def event_UIA_notification(
		self,
		obj,
		nextHandler,
		displayString=None,
		activityId=None,
		**kwargs,
	):
		nextHandler()
		monitor = self._monitor
		if not monitor or not displayString:
			return
		if not _sameTerminalContext(monitor["provider"], obj):
			return
		if not monitor["usesLiveOutput"]:
			log.info("Monitoring live Windows Terminal output notifications")
		monitor["usesLiveOutput"] = True
		self._handleLiveOutput(monitor, displayString)

	def _handleLiveOutputLines(self, obj, lines):
		monitor = self._monitor
		if not monitor or not _sameTerminalContext(monitor["provider"], obj):
			return
		if monitor["usesMinttyLog"]:
			return
		output = "".join(f"{line.rstrip()}\n" for line in lines if line.strip())
		if not output:
			return
		if not monitor["usesLiveOutput"]:
			log.info("Monitoring live Git Bash output lines")
		monitor["usesLiveOutput"] = True
		self._handleLiveOutput(monitor, output)

	def event_foreground(self, obj, nextHandler):
		nextHandler()
		self._cleanupDeadMinttyLogSessions()
		if self._monitor and not _monitorTargetIsAlive(self._monitor):
			self._stopMonitoring(showResults=False)

	def chooseNVDAObjectOverlayClasses(self, obj, clsList):
		appName, windowClassName = _objectIdentity(obj)
		if appName == "mintty" and windowClassName == "mintty":
			clsList.insert(0, MinttyLiveOutput)
		if getattr(obj, "role", None) != controlTypes.Role.LINK:
			return
		targetId = _resultTargetIdFromLink(obj)
		if not targetId:
			return
		obj._accessibleTerminalViewerTargetId = targetId
		clsList.insert(0, DetectionResultLink)

	@scriptHandler.script(
		# Translators: Description of the command that checks GitHub for add-on updates.
		description=_("Check AccessibleTerminalViewer for updates"),
	)
	def script_checkForUpdates(self, gesture):
		self._updateManager.check()


if globalVars.appArgs.secure:
	GlobalPlugin = globalPluginHandler.GlobalPlugin
