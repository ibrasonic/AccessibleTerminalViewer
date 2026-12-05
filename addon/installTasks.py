# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

import addonHandler
from logHandler import log
import os
from pathlib import Path
import re
import tempfile


_LEGACY_ADDON_NAME = "terminalVirtualView"
_MINTTY_BLOCK = re.compile(
	r"(?ms)^# BEGIN AccessibleTerminalViewer managed settings\r?\n.*?"
	r"^# END AccessibleTerminalViewer managed settings(?:\r?\n)?",
)
_MINTTY_LOG = re.compile(r"mintty\.\d+\.log")


def onInstall():
	for addon in addonHandler.getAvailableAddons():
		if (
			addon.manifest.get("name") == _LEGACY_ADDON_NAME
			and not addon.isPendingRemove
		):
			try:
				addon.requestRemove()
			except Exception:
				log.error(
					"Unable to schedule the legacy Terminal Virtual View add-on for removal",
					exc_info=True,
				)


def onUninstall():
	userProfile = os.environ.get("USERPROFILE")
	if userProfile:
		configPath = Path(userProfile) / ".minttyrc"
		if configPath.exists() and not configPath.is_symlink():
			try:
				current = configPath.read_text(encoding="utf-8")
				updated = _MINTTY_BLOCK.sub("", current).rstrip()
				if updated:
					configPath.write_text(
						updated + "\n",
						encoding="utf-8",
						newline="\n",
					)
				else:
					configPath.unlink()
			except (OSError, UnicodeError):
				log.error(
					"Unable to remove the AccessibleTerminalViewer mintty configuration",
					exc_info=True,
				)
	logDirectory = Path(tempfile.gettempdir()) / "AccessibleTerminalViewer"
	if (
		not logDirectory.exists()
		or logDirectory.is_symlink()
		or not logDirectory.is_dir()
	):
		return
	for path in logDirectory.iterdir():
		if path.is_file() and not path.is_symlink() and _MINTTY_LOG.fullmatch(path.name):
			try:
				path.unlink()
			except OSError:
				log.error(
					"Unable to remove an AccessibleTerminalViewer mintty log",
					exc_info=True,
				)
	try:
		logDirectory.rmdir()
	except OSError:
		pass
