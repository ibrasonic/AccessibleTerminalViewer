# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

import ctypes
from ctypes import wintypes


_CRED_TYPE_GENERIC = 1
_CRED_PERSIST_LOCAL_MACHINE = 2
_ERROR_NOT_FOUND = 1168
_TARGET_PREFIX = "AccessibleTerminalViewer"


class _CREDENTIALW(ctypes.Structure):
	_fields_ = [
		("Flags", wintypes.DWORD),
		("Type", wintypes.DWORD),
		("TargetName", wintypes.LPWSTR),
		("Comment", wintypes.LPWSTR),
		("LastWritten", wintypes.FILETIME),
		("CredentialBlobSize", wintypes.DWORD),
		("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
		("Persist", wintypes.DWORD),
		("AttributeCount", wintypes.DWORD),
		("Attributes", ctypes.c_void_p),
		("TargetAlias", wintypes.LPWSTR),
		("UserName", wintypes.LPWSTR),
	]


_PCREDENTIALW = ctypes.POINTER(_CREDENTIALW)
_advapi32 = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
_advapi32.CredWriteW.argtypes = (ctypes.POINTER(_CREDENTIALW), wintypes.DWORD)
_advapi32.CredWriteW.restype = wintypes.BOOL
_advapi32.CredReadW.argtypes = (
	wintypes.LPCWSTR,
	wintypes.DWORD,
	wintypes.DWORD,
	ctypes.POINTER(_PCREDENTIALW),
)
_advapi32.CredReadW.restype = wintypes.BOOL
_advapi32.CredDeleteW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD)
_advapi32.CredDeleteW.restype = wintypes.BOOL
_advapi32.CredFree.argtypes = (ctypes.c_void_p,)
_advapi32.CredFree.restype = None


def _targetName(provider):
	if provider not in ("groq", "google"):
		raise ValueError("Unsupported AI provider")
	return f"{_TARGET_PREFIX}/{provider}"


def saveApiKey(provider, apiKey):
	apiKey = apiKey.strip()
	if not apiKey:
		raise ValueError("The API key is empty")
	blob = apiKey.encode("utf-16-le")
	buffer = ctypes.create_string_buffer(blob)
	credential = _CREDENTIALW()
	credential.Type = _CRED_TYPE_GENERIC
	credential.TargetName = _targetName(provider)
	credential.CredentialBlobSize = len(blob)
	credential.CredentialBlob = ctypes.cast(
		buffer,
		ctypes.POINTER(ctypes.c_ubyte),
	)
	credential.Persist = _CRED_PERSIST_LOCAL_MACHINE
	credential.UserName = "AccessibleTerminalViewer"
	if not _advapi32.CredWriteW(ctypes.byref(credential), 0):
		raise ctypes.WinError(ctypes.get_last_error())


def loadApiKey(provider):
	credentialPointer = _PCREDENTIALW()
	if not _advapi32.CredReadW(
		_targetName(provider),
		_CRED_TYPE_GENERIC,
		0,
		ctypes.byref(credentialPointer),
	):
		error = ctypes.get_last_error()
		if error == _ERROR_NOT_FOUND:
			return ""
		raise ctypes.WinError(error)
	try:
		credential = credentialPointer.contents
		blob = ctypes.string_at(
			credential.CredentialBlob,
			credential.CredentialBlobSize,
		)
		return blob.decode("utf-16-le")
	finally:
		_advapi32.CredFree(credentialPointer)


def deleteApiKey(provider):
	if _advapi32.CredDeleteW(_targetName(provider), _CRED_TYPE_GENERIC, 0):
		return True
	error = ctypes.get_last_error()
	if error == _ERROR_NOT_FOUND:
		return False
	raise ctypes.WinError(error)
