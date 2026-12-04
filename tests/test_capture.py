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


if __name__ == "__main__":
	unittest.main()
