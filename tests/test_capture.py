import ast
from pathlib import Path
from types import SimpleNamespace
import unittest


PLUGIN_PATH = (
	Path(__file__).parents[1]
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "__init__.py"
)


def loadGetText():
	tree = ast.parse(PLUGIN_PATH.read_text(encoding="utf-8"))
	names = {
		"_objectIdentity",
		"_ia2ClassNames",
		"_isVsCodeObject",
		"_isVsCodeAccessibleViewObject",
		"_isVsCodeTerminalObject",
		"_iterDescendants",
		"_getText",
		"_getVsCodeAccessibleViewText",
	}
	functions = [
		node
		for node in tree.body
		if isinstance(node, ast.FunctionDef) and node.name in names
	]
	module = ast.Module(body=functions, type_ignores=[])
	namespace = {
		"deque": __import__("collections").deque,
		"comtypes": SimpleNamespace(COMError=RuntimeError),
		"controlTypes": SimpleNamespace(
			Role=SimpleNamespace(EDITABLETEXT="editable", ROW="row"),
		),
		"_MAX_OBJECTS_TO_SEARCH": 100,
		"_VSCODE_APP_NAMES": {"code"},
		"textInfos": SimpleNamespace(
			POSITION_ALL="all",
			POSITION_FIRST="first",
			UNIT_STORY="story",
		),
		"log": SimpleNamespace(
			debugWarning=lambda *args, **kwargs: None,
			error=lambda *args, **kwargs: None,
		),
	}
	exec(compile(module, str(PLUGIN_PATH), "exec"), namespace)
	return namespace["_getText"]


def loadTerminalContextFunctions():
	tree = ast.parse(PLUGIN_PATH.read_text(encoding="utf-8"))
	names = {
		"_objectIdentity",
		"_ia2ClassNames",
		"_isVsCodeObject",
		"_isVsCodeAccessibleViewObject",
		"_isVsCodeTerminalObject",
		"_isTerminalObject",
		"_topLevelWindowHandle",
		"_sameTerminalContext",
	}
	functions = [
		node
		for node in tree.body
		if isinstance(node, ast.FunctionDef) and node.name in names
	]
	module = ast.Module(body=functions, type_ignores=[])
	namespace = {
		"_TERMINAL_APP_NAMES": {"mintty", "windowsterminal"},
		"_TERMINAL_WINDOW_CLASSES": {"mintty", "termcontrol"},
		"_VSCODE_APP_NAMES": {"code"},
		"comtypes": SimpleNamespace(COMError=RuntimeError),
		"controlTypes": SimpleNamespace(
			Role=SimpleNamespace(EDITABLETEXT="editable"),
		),
		"winUser": SimpleNamespace(
			GA_ROOT=2,
			getAncestor=lambda handle, flag: handle // 100,
		),
	}
	exec(compile(module, str(PLUGIN_PATH), "exec"), namespace)
	return namespace


def loadMinttyLiveOutput(activePlugin):
	tree = ast.parse(PLUGIN_PATH.read_text(encoding="utf-8"))
	overlay = next(
		node
		for node in tree.body
		if isinstance(node, ast.ClassDef) and node.name == "MinttyLiveOutput"
	)
	module = ast.Module(body=[overlay], type_ignores=[])
	namespace = {
		"_activePluginRef": lambda: activePlugin,
	}
	exec(compile(module, str(PLUGIN_PATH), "exec"), namespace)
	return namespace["MinttyLiveOutput"]


class CaptureTests(unittest.TestCase):
	def test_reads_entire_document_range(self):
		positions = []
		info = SimpleNamespace(clipboardText="beginning\n...\nvisible end")
		provider = SimpleNamespace(
			makeTextInfo=lambda position: positions.append(position) or info,
		)

		self.assertEqual(
			loadGetText()(provider),
			"beginning\n...\nvisible end",
		)
		self.assertEqual(positions, ["all"])

	def test_falls_back_to_expanded_story_when_all_is_unsupported(self):
		expandedUnits = []
		info = SimpleNamespace(
			clipboardText="fallback buffer",
			expand=expandedUnits.append,
		)

		def makeTextInfo(position):
			if position == "all":
				raise NotImplementedError
			return info

		provider = SimpleNamespace(makeTextInfo=makeTextInfo)

		self.assertEqual(loadGetText()(provider), "fallback buffer")
		self.assertEqual(expandedUnits, ["story"])

	def test_reads_vscode_terminal_accessibility_rows(self):
		rowOne = SimpleNamespace(
			name="PS C:\\> nmap scanme.nmap.org",
			role="row",
			simpleFirstChild=None,
			simpleNext=None,
		)
		rowTwo = SimpleNamespace(
			name="PORT  STATE  SERVICE",
			role="row",
			simpleFirstChild=None,
			simpleNext=None,
		)
		rowOne.simpleNext = rowTwo
		provider = SimpleNamespace(
			IA2Attributes={"class": "xterm-accessibility-tree"},
			appModule=SimpleNamespace(appName="code"),
			role="table",
			parent=None,
			simpleFirstChild=rowOne,
			simpleNext=None,
		)

		self.assertEqual(
			loadGetText()(provider),
			"PS C:\\> nmap scanme.nmap.org\nPORT  STATE  SERVICE",
		)

	def test_reads_vscode_accessible_view_through_raw_ia2_text(self):
		textObject = SimpleNamespace(
			nCharacters=22,
			text=lambda start, end: (
				"first line\nsecond line"
				if (start, end) == (0, 22)
				else self.fail("Unexpected IA2 text range")
			),
		)
		provider = SimpleNamespace(
			IAccessibleTextObject=textObject,
			makeTextInfo=lambda _position: self.fail("Text range should not be created"),
		)

		namespace = loadGetText()
		self.assertEqual(
			namespace.__globals__["_getVsCodeAccessibleViewText"](provider),
			"first line\nsecond line",
		)

	def test_terminal_context_accepts_different_children_of_same_window(self):
		functions = loadTerminalContextFunctions()
		appModule = SimpleNamespace(appName="windowsterminal")
		provider = SimpleNamespace(
			windowHandle=1001,
			appModule=appModule,
			processID=200,
			windowClassName="termcontrol",
		)
		notification = SimpleNamespace(
			windowHandle=1099,
			appModule=appModule,
			processID=200,
			windowClassName="termcontrol",
		)

		self.assertTrue(
			functions["_sameTerminalContext"](provider, notification),
		)

	def test_terminal_context_rejects_another_terminal_window(self):
		functions = loadTerminalContextFunctions()
		appModule = SimpleNamespace(appName="windowsterminal")
		provider = SimpleNamespace(
			windowHandle=1001,
			appModule=appModule,
			processID=200,
			windowClassName="termcontrol",
		)
		notification = SimpleNamespace(
			windowHandle=1101,
			appModule=appModule,
			processID=200,
			windowClassName="termcontrol",
		)

		self.assertFalse(
			functions["_sameTerminalContext"](provider, notification),
		)

	def test_terminal_context_accepts_mintty_wrappers_from_same_process(self):
		functions = loadTerminalContextFunctions()
		appModule = SimpleNamespace(appName="mintty")
		provider = SimpleNamespace(
			windowHandle=1001,
			appModule=appModule,
			processID=26764,
			windowClassName="mintty",
		)
		refreshedProvider = SimpleNamespace(
			windowHandle=1101,
			appModule=appModule,
			processID=26764,
			windowClassName="mintty",
		)

		self.assertTrue(
			functions["_sameTerminalContext"](provider, refreshedProvider),
		)

	def test_terminal_context_accepts_vscode_xterm_objects_only(self):
		functions = loadTerminalContextFunctions()
		appModule = SimpleNamespace(appName="code")
		root = SimpleNamespace(
			windowHandle=1001,
			appModule=appModule,
			processID=300,
			windowClassName="chrome_widgetwin_1",
			IA2Attributes={"class": "xterm-accessibility"},
			parent=None,
			role="group",
		)
		provider = SimpleNamespace(
			windowHandle=1002,
			appModule=appModule,
			processID=300,
			windowClassName="chrome_renderwidgethosthwnd",
			IA2Attributes={"class": "xterm-accessibility-tree"},
			parent=root,
			role="table",
		)
		row = SimpleNamespace(
			windowHandle=1003,
			appModule=appModule,
			processID=300,
			windowClassName="chrome_renderwidgethosthwnd",
			IA2Attributes={},
			parent=provider,
			role="row",
		)
		editor = SimpleNamespace(
			windowHandle=1004,
			appModule=appModule,
			processID=300,
			windowClassName="chrome_renderwidgethosthwnd",
			IA2Attributes={"class": "monaco-editor"},
			parent=None,
			role="editable",
			name="Editor",
		)

		self.assertTrue(functions["_sameTerminalContext"](provider, row))
		self.assertFalse(functions["_sameTerminalContext"](provider, editor))

	def test_vscode_accessible_view_is_identified_by_container_class(self):
		functions = loadTerminalContextFunctions()
		appModule = SimpleNamespace(appName="code")
		container = SimpleNamespace(
			IA2Attributes={"class": "accessible-view"},
			appModule=appModule,
			parent=None,
			name="",
		)
		editor = SimpleNamespace(
			IA2Attributes={"class": "monaco-editor"},
			appModule=appModule,
			parent=container,
			name="",
		)

		self.assertTrue(functions["_isVsCodeAccessibleViewObject"](editor))

	def test_mintty_live_lines_reach_native_nvda_and_monitor(self):
		nativeLines = []
		monitoredLines = []
		plugin = SimpleNamespace(
			_handleLiveOutputLines=lambda obj, lines: monitoredLines.extend(lines),
		)
		overlay = loadMinttyLiveOutput(plugin)

		class NativeLiveText:
			def _reportNewLines(self, lines):
				nativeLines.extend(lines)

		class MinttyTerminal(overlay, NativeLiveText):
			pass

		terminal = MinttyTerminal()
		terminal._reportNewLines(["first", "target", "last"])

		self.assertEqual(nativeLines, ["first", "target", "last"])
		self.assertEqual(monitoredLines, ["first", "target", "last"])


if __name__ == "__main__":
	unittest.main()
