# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

import ctypes
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import time
import uuid

import api
import comtypes
from logHandler import log


_PROTOCOL_VERSION = 1
_MAX_METADATA_BYTES = 4096
_MAX_RESPONSE_BYTES = 16 * 1024 * 1024
_REQUEST_TIMEOUT_SECONDS = 8
_TOKEN_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_HASH_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_BRIDGE_DIRECTORY = Path(os.environ["LOCALAPPDATA"]) / "AccessibleTerminalViewer"
_BRIDGE_METADATA_PATTERN = "vscode-bridge-*.json"


class BridgeError(RuntimeError):
	def __init__(self, code, *, copied=False, clipboardText=None, clipboardHash=None):
		super().__init__(code)
		self.code = code
		self.copied = copied
		self.clipboardText = clipboardText
		self.clipboardHash = clipboardHash


class _IDataObject(comtypes.IUnknown):
	_iid_ = comtypes.GUID("{0000010e-0000-0000-C000-000000000046}")
	_methods_ = []


_ole32 = ctypes.OleDLL("ole32")
_ole32.OleInitialize.argtypes = [ctypes.c_void_p]
_ole32.OleInitialize.restype = ctypes.c_long
_ole32.OleUninitialize.argtypes = []
_ole32.OleUninitialize.restype = None
_ole32.OleGetClipboard.argtypes = [ctypes.POINTER(ctypes.POINTER(_IDataObject))]
_ole32.OleGetClipboard.restype = ctypes.c_long
_ole32.OleSetClipboard.argtypes = [ctypes.POINTER(_IDataObject)]
_ole32.OleSetClipboard.restype = ctypes.c_long
_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.CountClipboardFormats.argtypes = []
_user32.CountClipboardFormats.restype = ctypes.c_int
_user32.OpenClipboard.argtypes = [ctypes.c_void_p]
_user32.OpenClipboard.restype = ctypes.c_bool
_user32.EmptyClipboard.argtypes = []
_user32.EmptyClipboard.restype = ctypes.c_bool
_user32.CloseClipboard.argtypes = []
_user32.CloseClipboard.restype = ctypes.c_bool


def _checkHresult(result):
	if result < 0:
		raise OSError(f"Clipboard operation failed with HRESULT 0x{result & 0xFFFFFFFF:08X}")


def _setOleClipboardWithRetry(dataObject):
	lastError = None
	for attempt in range(5):
		try:
			_checkHresult(_ole32.OleSetClipboard(dataObject))
			return
		except OSError as error:
			lastError = error
			if attempt < 4:
				time.sleep(0.05)
	raise lastError


def _openClipboardWithRetry():
	for attempt in range(5):
		if _user32.OpenClipboard(None):
			return
		if attempt < 4:
			time.sleep(0.05)
	raise ctypes.WinError(ctypes.get_last_error())


class ClipboardSnapshot:
	def __init__(self, dataObject, wasEmpty, oleInitialized):
		self._dataObject = dataObject
		self._wasEmpty = wasEmpty
		self._oleInitialized = oleInitialized

	@classmethod
	def capture(cls):
		_checkHresult(_ole32.OleInitialize(None))
		try:
			if _user32.CountClipboardFormats() == 0:
				return cls(None, True, True)
			dataObject = ctypes.POINTER(_IDataObject)()
			_checkHresult(_ole32.OleGetClipboard(ctypes.byref(dataObject)))
			if not dataObject:
				raise OSError("The current clipboard data could not be preserved")
			return cls(dataObject, False, True)
		except Exception:
			_ole32.OleUninitialize()
			raise

	def restoreIfUnchanged(self, capturedText=None, capturedHash=None):
		try:
			currentText = api.getClipData()
		except Exception:
			log.error("Unable to verify the clipboard after VS Code capture", exc_info=True)
			return False
		if not isinstance(currentText, str):
			matchesCapture = False
		elif capturedText is not None:
			matchesCapture = (
				currentText.replace("\r\n", "\n")
				== capturedText.replace("\r\n", "\n")
			)
		elif capturedHash is not None:
			matchesCapture = (
				hashlib.sha256(currentText.encode("utf-8")).hexdigest()
				== capturedHash
			)
		else:
			matchesCapture = False
		if not matchesCapture:
			log.warning("The clipboard changed during VS Code capture; preserving the newer content")
			return False
		try:
			if self._wasEmpty:
				_openClipboardWithRetry()
				try:
					if not _user32.EmptyClipboard():
						raise ctypes.WinError(ctypes.get_last_error())
				finally:
					_user32.CloseClipboard()
			else:
				_setOleClipboardWithRetry(self._dataObject)
			return True
		except Exception:
			log.error("Unable to restore the clipboard after VS Code capture", exc_info=True)
			return False

	def release(self):
		self._dataObject = None
		if self._oleInitialized:
			self._oleInitialized = False
			_ole32.OleUninitialize()


def _loadBridgeMetadataFile(path):
	if path.stat().st_size > _MAX_METADATA_BYTES:
		raise BridgeError("invalidBridgeMetadata")
	metadata = json.loads(path.read_text(encoding="utf-8"))
	if (
		not isinstance(metadata, dict)
		or metadata.get("version") != _PROTOCOL_VERSION
		or not isinstance(metadata.get("port"), int)
		or not 1 <= metadata["port"] <= 65535
		or not isinstance(metadata.get("token"), str)
		or not _TOKEN_PATTERN.fullmatch(metadata["token"])
	):
		raise BridgeError("invalidBridgeMetadata")
	return metadata


def _loadBridgeMetadata():
	try:
		paths = sorted(
			_BRIDGE_DIRECTORY.glob(_BRIDGE_METADATA_PATTERN),
			key=lambda path: path.stat().st_mtime,
			reverse=True,
		)
	except OSError:
		raise BridgeError("bridgeUnavailable") from None
	metadata = []
	for path in paths:
		try:
			metadata.append(_loadBridgeMetadataFile(path))
		except (OSError, ValueError, TypeError, BridgeError):
			log.debugWarning("Ignoring invalid VS Code bridge metadata at %s", path)
	if not metadata:
		raise BridgeError("bridgeUnavailable")
	return metadata


def _requestSnapshotFromBridge(metadata, requestId):
	body = json.dumps(
		{
			"version": _PROTOCOL_VERSION,
			"id": requestId,
			"action": "snapshot",
		},
		separators=(",", ":"),
	).encode("utf-8")
	connection = http.client.HTTPConnection(
		"127.0.0.1",
		metadata["port"],
		timeout=_REQUEST_TIMEOUT_SECONDS,
	)
	try:
		connection.request(
			"POST",
			"/snapshot",
			body=body,
			headers={
				"Authorization": f"Bearer {metadata['token']}",
				"Content-Type": "application/json",
				"Content-Length": str(len(body)),
			},
		)
		response = connection.getresponse()
		payloadBytes = response.read(_MAX_RESPONSE_BYTES + 1)
	except (OSError, http.client.HTTPException):
		raise BridgeError("bridgeUnavailable") from None
	finally:
		connection.close()
	if len(payloadBytes) > _MAX_RESPONSE_BYTES:
		raise BridgeError("snapshotTooLarge")
	try:
		payload = json.loads(payloadBytes.decode("utf-8"))
	except (UnicodeDecodeError, ValueError, TypeError):
		raise BridgeError("invalidBridgeResponse") from None
	if not isinstance(payload, dict) or payload.get("id") != requestId:
		raise BridgeError("invalidBridgeResponse")
	copied = payload.get("copied") is True
	clipboardText = payload.get("clipboardText")
	if clipboardText is not None and not isinstance(clipboardText, str):
		raise BridgeError("invalidBridgeResponse")
	clipboardHash = payload.get("clipboardHash")
	if clipboardHash is not None and (
		not isinstance(clipboardHash, str)
		or not _HASH_PATTERN.fullmatch(clipboardHash)
	):
		raise BridgeError("invalidBridgeResponse")
	if response.status != 200 or payload.get("ok") is not True:
		code = payload.get("error")
		if not isinstance(code, str):
			code = "captureFailed"
		raise BridgeError(
			code,
			copied=copied,
			clipboardText=clipboardText,
			clipboardHash=clipboardHash,
		)
	text = payload.get("text")
	if not isinstance(text, str):
		raise BridgeError(
			"invalidBridgeResponse",
			copied=copied,
			clipboardText=clipboardText,
		)
	return {
		"text": text.replace("\0", " ").rstrip(),
		"clipboardText": clipboardText if clipboardText is not None else text,
		"copied": copied,
	}


def requestSnapshot():
	lastError = None
	for metadata in _loadBridgeMetadata():
		requestId = str(uuid.uuid4())
		try:
			return _requestSnapshotFromBridge(metadata, requestId)
		except BridgeError as error:
			lastError = error
			if error.code not in {"bridgeUnavailable", "windowNotFocused"}:
				raise
	raise lastError or BridgeError("bridgeUnavailable")
