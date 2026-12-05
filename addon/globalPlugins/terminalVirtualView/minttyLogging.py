# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

import os
from pathlib import Path
import re
import tempfile


_BLOCK_START = "# BEGIN AccessibleTerminalViewer managed settings"
_BLOCK_END = "# END AccessibleTerminalViewer managed settings"
_MANAGED_BLOCK = re.compile(
	rf"(?ms)^{re.escape(_BLOCK_START)}\r?\n.*?^{re.escape(_BLOCK_END)}(?:\r?\n)?",
)
_LOG_FILE = re.compile(r"mintty\.(\d+)\.log")


def getLogDirectory():
	return Path(tempfile.gettempdir()) / "AccessibleTerminalViewer"


def getLogPath(processID):
	processID = int(processID)
	if processID <= 0:
		raise ValueError("Mintty process ID must be positive")
	return getLogDirectory() / f"mintty.{processID}.log"


def getConfigPath():
	userProfile = os.environ.get("USERPROFILE")
	if not userProfile:
		raise RuntimeError("The Windows user profile directory is unavailable")
	return Path(userProfile) / ".minttyrc"


def _managedBlock():
	logPattern = (getLogDirectory() / "mintty.$p.log").as_posix()
	return (
		f"{_BLOCK_START}\n"
		f"Log={logPattern}\n"
		"Logging=no\n"
		"LogFilter=1\n"
		f"{_BLOCK_END}\n"
	)


def ensureConfiguration():
	configPath = getConfigPath()
	if configPath.is_symlink():
		raise RuntimeError("Refusing to modify a symbolic-link mintty configuration")
	try:
		current = configPath.read_text(encoding="utf-8") if configPath.exists() else ""
	except UnicodeDecodeError as error:
		raise RuntimeError("The mintty configuration is not valid UTF-8") from error
	block = _managedBlock()
	withoutManagedBlock = _MANAGED_BLOCK.sub("", current).rstrip()
	updated = f"{withoutManagedBlock}\n\n{block}" if withoutManagedBlock else block
	if current.replace("\r\n", "\n") == updated:
		getLogDirectory().mkdir(mode=0o700, parents=True, exist_ok=True)
		return False

	configPath.parent.mkdir(parents=True, exist_ok=True)
	getLogDirectory().mkdir(mode=0o700, parents=True, exist_ok=True)
	handle, temporaryName = tempfile.mkstemp(
		prefix=".AccessibleTerminalViewer-mintty-",
		suffix=".tmp",
		dir=configPath.parent,
		text=True,
	)
	try:
		with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as temporary:
			temporary.write(updated)
			temporary.flush()
			os.fsync(temporary.fileno())
		os.replace(temporaryName, configPath)
	except Exception:
		try:
			os.unlink(temporaryName)
		except FileNotFoundError:
			pass
		raise
	return True


def removeConfiguration():
	configPath = getConfigPath()
	if not configPath.exists() or configPath.is_symlink():
		return False
	try:
		current = configPath.read_text(encoding="utf-8")
	except UnicodeDecodeError:
		return False
	updated = _MANAGED_BLOCK.sub("", current).rstrip()
	if updated:
		updated += "\n"
		configPath.write_text(updated, encoding="utf-8", newline="\n")
	else:
		configPath.unlink()
	return True


def cleanupLogs(exclude=()):
	logDirectory = getLogDirectory()
	if not logDirectory.exists():
		return
	excluded = {Path(path).resolve() for path in exclude}
	for path in logDirectory.iterdir():
		if (
			path.is_file()
			and not path.is_symlink()
			and _LOG_FILE.fullmatch(path.name)
			and path.resolve() not in excluded
		):
			try:
				path.unlink()
			except OSError:
				pass


def readAppended(path, offset):
	path = Path(path)
	try:
		with path.open("rb") as stream:
			stream.seek(offset)
			data = stream.read()
			return data, stream.tell()
	except FileNotFoundError:
		return b"", offset
