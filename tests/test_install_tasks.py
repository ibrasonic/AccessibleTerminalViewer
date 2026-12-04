import importlib.util
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


MODULE_PATH = Path(__file__).parents[1] / "addon" / "installTasks.py"


class InstallTasksTests(unittest.TestCase):
	def test_legacy_addon_is_scheduled_for_removal(self):
		legacyAddon = SimpleNamespace(
			manifest={"name": "terminalVirtualView"},
			isPendingRemove=False,
			requestRemove=lambda: setattr(legacyAddon, "removed", True),
			removed=False,
		)
		currentAddon = SimpleNamespace(
			manifest={"name": "AccessibleTerminalViewer"},
			isPendingRemove=False,
			requestRemove=lambda: setattr(currentAddon, "removed", True),
			removed=False,
		)
		addonHandler = SimpleNamespace(
			getAvailableAddons=lambda: [legacyAddon, currentAddon],
		)
		logHandler = SimpleNamespace(
			log=SimpleNamespace(error=lambda *args, **kwargs: None),
		)

		with patch.dict(
			"sys.modules",
			{"addonHandler": addonHandler, "logHandler": logHandler},
		):
			spec = importlib.util.spec_from_file_location("installTasks", MODULE_PATH)
			module = importlib.util.module_from_spec(spec)
			spec.loader.exec_module(module)
			module.onInstall()

		self.assertTrue(legacyAddon.removed)
		self.assertFalse(currentAddon.removed)

	def test_uninstall_removes_only_managed_mintty_settings(self):
		with tempfile.TemporaryDirectory() as temporaryDirectory:
			root = Path(temporaryDirectory)
			profile = root / "profile"
			temp = root / "temp"
			profile.mkdir()
			temp.mkdir()
			configPath = profile / ".minttyrc"
			configPath.write_text(
				"Font=Consolas\n"
				"# BEGIN AccessibleTerminalViewer managed settings\n"
				"Log=C:/temp/mintty.$p.log\n"
				"Logging=no\n"
				"# END AccessibleTerminalViewer managed settings\n",
				encoding="utf-8",
			)
			logDirectory = temp / "AccessibleTerminalViewer"
			logDirectory.mkdir()
			(logDirectory / "mintty.123.log").write_text("output", encoding="utf-8")
			(logDirectory / "keep.txt").write_text("keep", encoding="utf-8")
			addonHandler = SimpleNamespace(getAvailableAddons=lambda: [])
			logHandler = SimpleNamespace(
				log=SimpleNamespace(error=lambda *args, **kwargs: None),
			)

			with (
				patch.dict(
					"sys.modules",
					{"addonHandler": addonHandler, "logHandler": logHandler},
				),
				patch.dict(os.environ, {"USERPROFILE": str(profile)}),
				patch("tempfile.gettempdir", return_value=str(temp)),
			):
				spec = importlib.util.spec_from_file_location(
					"installTasksUninstall",
					MODULE_PATH,
				)
				module = importlib.util.module_from_spec(spec)
				spec.loader.exec_module(module)
				module.onUninstall()

			self.assertEqual(
				configPath.read_text(encoding="utf-8"),
				"Font=Consolas\n",
			)
			self.assertFalse((logDirectory / "mintty.123.log").exists())
			self.assertTrue((logDirectory / "keep.txt").exists())


if __name__ == "__main__":
	unittest.main()
