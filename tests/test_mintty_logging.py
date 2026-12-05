import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


MODULE_PATH = (
	Path(__file__).parents[1]
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "minttyLogging.py"
)
SPEC = importlib.util.spec_from_file_location("minttyLogging", MODULE_PATH)
minttyLogging = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(minttyLogging)


class MinttyLoggingTests(unittest.TestCase):
	def setUp(self):
		self.temporaryDirectory = tempfile.TemporaryDirectory()
		self.addCleanup(self.temporaryDirectory.cleanup)
		self.root = Path(self.temporaryDirectory.name)
		self.profile = self.root / "profile"
		self.temp = self.root / "temp"
		self.profile.mkdir()
		self.temp.mkdir()
		self.patches = [
			patch.dict(os.environ, {"USERPROFILE": str(self.profile)}),
			patch.object(
				minttyLogging.tempfile,
				"gettempdir",
				return_value=str(self.temp),
			),
		]
		for activePatch in self.patches:
			activePatch.start()
			self.addCleanup(activePatch.stop)

	def test_configuration_is_atomic_and_preserves_user_settings(self):
		configPath = self.profile / ".minttyrc"
		configPath.write_text("Font=Consolas\nRows=40\n", encoding="utf-8")

		self.assertTrue(minttyLogging.ensureConfiguration())
		config = configPath.read_text(encoding="utf-8")

		self.assertIn("Font=Consolas\nRows=40", config)
		self.assertIn("Logging=no", config)
		self.assertIn("LogFilter=1", config)
		self.assertIn("mintty.$p.log", config)
		self.assertFalse(minttyLogging.ensureConfiguration())

	def test_configuration_can_be_removed_without_removing_user_settings(self):
		configPath = self.profile / ".minttyrc"
		configPath.write_text("Font=Consolas\n", encoding="utf-8")
		minttyLogging.ensureConfiguration()

		self.assertTrue(minttyLogging.removeConfiguration())
		self.assertEqual(
			configPath.read_text(encoding="utf-8"),
			"Font=Consolas\n",
		)

	def test_incremental_reads_do_not_repeat_output(self):
		logPath = minttyLogging.getLogPath(1234)
		logPath.write_bytes(b"first\n")

		first, offset = minttyLogging.readAppended(logPath, 0)
		with logPath.open("ab") as stream:
			stream.write(b"second\n")
		second, offset = minttyLogging.readAppended(logPath, offset)

		self.assertEqual(first, b"first\n")
		self.assertEqual(second, b"second\n")
		self.assertEqual(offset, logPath.stat().st_size)

	def test_discovers_msys_log_when_pid_differs_from_windows_pid(self):
		expectedWindowsPath = minttyLogging.getLogPath(26764)
		actualMsysPath = expectedWindowsPath.parent / "mintty.1965.log"
		actualMsysPath.write_bytes(b"output\n")

		self.assertEqual(minttyLogging.findLogPaths(), [actualMsysPath])

	def test_cleanup_removes_only_owned_log_names(self):
		logDirectory = minttyLogging.getLogDirectory()
		logDirectory.mkdir(parents=True)
		owned = logDirectory / "mintty.1234.log"
		unrelated = logDirectory / "notes.log"
		owned.write_text("output", encoding="utf-8")
		unrelated.write_text("keep", encoding="utf-8")

		minttyLogging.cleanupLogs()

		self.assertFalse(owned.exists())
		self.assertTrue(unrelated.exists())

	def test_cleanup_preserves_excluded_live_session_log(self):
		logDirectory = minttyLogging.getLogDirectory()
		logDirectory.mkdir(parents=True)
		active = logDirectory / "mintty.1234.log"
		stale = logDirectory / "mintty.5678.log"
		active.write_text("active", encoding="utf-8")
		stale.write_text("stale", encoding="utf-8")

		minttyLogging.cleanupLogs(exclude=[active])

		self.assertTrue(active.exists())
		self.assertFalse(stale.exists())

	def test_log_path_rejects_invalid_process_ids(self):
		with self.assertRaises(ValueError):
			minttyLogging.getLogPath(0)

	def test_reads_reject_paths_outside_the_owned_log_directory(self):
		outsidePath = self.root / "mintty.1234.log"
		outsidePath.write_text("private", encoding="utf-8")

		with self.assertRaises(RuntimeError):
			minttyLogging.readAppended(outsidePath, 0)

	def test_log_directory_rejects_an_existing_file(self):
		logDirectory = minttyLogging.getLogDirectory()
		logDirectory.write_text("not a directory", encoding="utf-8")

		with self.assertRaises(RuntimeError):
			minttyLogging.ensureLogDirectory()


if __name__ == "__main__":
	unittest.main()
