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
	function = next(
		node
		for node in tree.body
		if isinstance(node, ast.FunctionDef) and node.name == "_getText"
	)
	module = ast.Module(body=[function], type_ignores=[])
	namespace = {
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
		"comtypes": SimpleNamespace(COMError=RuntimeError),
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
