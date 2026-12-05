# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

import ctypes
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
_FILE_ATTRIBUTE_REPARSE_POINT = 0x400
_INVALID_FILE_ATTRIBUTES = 0xFFFFFFFF


def getLogDirectory():
	return Path(tempfile.gettempdir()) / "AccessibleTerminalViewer"


def _isReparsePoint(path):
	attributes = ctypes.windll.kernel32.GetFileAttributesW(str(path))
	if attributes == _INVALID_FILE_ATTRIBUTES:
		raise OSError(f"Unable to inspect {path}")
	return bool(attributes & _FILE_ATTRIBUTE_REPARSE_POINT)


def ensureLogDirectory():
	logDirectory = getLogDirectory()
	if logDirectory.exists():
		if (
			logDirectory.is_symlink()
			or _isReparsePoint(logDirectory)
			or not logDirectory.is_dir()
		):
			raise RuntimeError("The Git Bash log directory is not a safe directory")
	else:
		logDirectory.mkdir(mode=0o700, parents=True)
	return logDirectory


def getLogPath(processID):
	processID = int(processID)
	if processID <= 0:
		raise ValueError("Mintty process ID must be positive")
	return ensureLogDirectory() / f"mintty.{processID}.log"


def findLogPaths():
	logDirectory = ensureLogDirectory()
	return sorted(
		path
		for path in logDirectory.iterdir()
		if (
			path.is_file()
			and not path.is_symlink()
			and not _isReparsePoint(path)
			and _LOG_FILE.fullmatch(path.name)
		)
	)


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
		ensureLogDirectory()
		return False

	configPath.parent.mkdir(parents=True, exist_ok=True)
	ensureLogDirectory()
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
	logDirectory = ensureLogDirectory()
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
	logDirectory = ensureLogDirectory()
	if (
		path.is_symlink()
		or path.parent.resolve() != logDirectory.resolve()
		or not _LOG_FILE.fullmatch(path.name)
		or (
			path.exists()
			and (_isReparsePoint(path) or not path.is_file())
		)
	):
		raise RuntimeError("Refusing to read an untrusted Git Bash log path")
	try:
		with path.open("rb") as stream:
			stream.seek(offset)
			data = stream.read()
			return data, stream.tell()
	except FileNotFoundError:
		return b"", offset
