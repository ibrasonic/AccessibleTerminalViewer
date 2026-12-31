import importlib.util
import ctypes
import hashlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch


BRIDGE_PATH = (
	Path(__file__).parents[1]
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "vscodeBridge.py"
)


def loadBridgeModule():
	class FakeIUnknown(ctypes.Structure):
		_fields_ = []

	stubs = {
		"api": SimpleNamespace(getClipData=lambda: ""),
		"comtypes": SimpleNamespace(
			IUnknown=FakeIUnknown,
			GUID=lambda value: value,
		),
		"logHandler": SimpleNamespace(
		log=SimpleNamespace(
			debugWarning=lambda *args, **kwargs: None,
			warning=lambda *args, **kwargs: None,
			error=lambda *args, **kwargs: None,
		),
		),
	}
	previous = {name: sys.modules.get(name) for name in stubs}
	sys.modules.update(stubs)
	try:
		spec = importlib.util.spec_from_file_location("testVscodeBridgeModule", BRIDGE_PATH)
		module = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(module)
		return module
	finally:
		for name, original in previous.items():
			if original is None:
				sys.modules.pop(name, None)
			else:
				sys.modules[name] = original


class BridgeServer:
	def __init__(self, token, responseFactory):
		self.token = token
		self.responseFactory = responseFactory
		owner = self

		class Handler(BaseHTTPRequestHandler):
			def do_POST(self):
				length = int(self.headers["Content-Length"])
				request = json.loads(self.rfile.read(length).decode("utf-8"))
				if self.headers.get("Authorization") != f"Bearer {owner.token}":
					self.send_response(401)
					self.end_headers()
					return
				status, payload = owner.responseFactory(request)
				body = json.dumps(payload).encode("utf-8")
				self.send_response(status)
				self.send_header("Content-Type", "application/json")
				self.send_header("Content-Length", str(len(body)))
				self.end_headers()
				self.wfile.write(body)

			def log_message(self, format, *args):
				pass

		self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
		self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

	@property
	def metadata(self):
		return {
			"version": 1,
			"port": self.server.server_port,
			"token": self.token,
		}

	def __enter__(self):
		self.thread.start()
		return self

	def __exit__(self, excType, excValue, traceback):
		self.server.shutdown()
		self.server.server_close()
		self.thread.join()


class VsCodeBridgeTests(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.bridge = loadBridgeModule()

	def test_requests_authenticated_terminal_snapshot(self):
		token = "a" * 64

		def respond(request):
			return 200, {
				"version": 1,
				"id": request["id"],
				"ok": True,
				"text": "first line\0\nsecond line\n",
				"clipboardText": "first line\0\nsecond line\n",
				"copied": True,
			}

		with BridgeServer(token, respond) as server:
			with patch.object(self.bridge, "_loadBridgeMetadata", return_value=[server.metadata]):
				result = self.bridge.requestSnapshot()

		self.assertEqual(result["text"], "first line \nsecond line")
		self.assertEqual(result["clipboardText"], "first line\0\nsecond line\n")
		self.assertTrue(result["copied"])

	def test_tries_other_vscode_windows_when_first_is_not_focused(self):
		token = "b" * 64

		def notFocused(request):
			return 409, {
				"version": 1,
				"id": request["id"],
				"ok": False,
				"error": "windowNotFocused",
				"copied": False,
			}

		def success(request):
			return 200, {
				"version": 1,
				"id": request["id"],
				"ok": True,
				"text": "focused terminal",
				"clipboardText": "focused terminal",
				"copied": True,
			}

		with BridgeServer(token, notFocused) as first:
			with BridgeServer(token, success) as second:
				with patch.object(
					self.bridge,
					"_loadBridgeMetadata",
					return_value=[first.metadata, second.metadata],
				):
					result = self.bridge.requestSnapshot()

		self.assertEqual(result["text"], "focused terminal")

	def test_rejects_response_for_a_different_request(self):
		token = "c" * 64

		def respond(_request):
			return 200, {
				"version": 1,
				"id": "different-request",
				"ok": True,
				"text": "wrong",
				"clipboardText": "wrong",
				"copied": True,
			}

		with BridgeServer(token, respond) as server:
			with patch.object(self.bridge, "_loadBridgeMetadata", return_value=[server.metadata]):
				with self.assertRaises(self.bridge.BridgeError) as error:
					self.bridge.requestSnapshot()

		self.assertEqual(error.exception.code, "invalidBridgeResponse")

	def test_does_not_restore_over_newer_clipboard_content(self):
		snapshot = self.bridge.ClipboardSnapshot(None, True, False)
		with patch.object(self.bridge.api, "getClipData", return_value="new content"):
			with patch.object(self.bridge._user32, "OpenClipboard") as openClipboard:
				self.assertFalse(snapshot.restoreIfUnchanged("terminal content"))

		openClipboard.assert_not_called()

	def test_restores_clipboard_when_hash_matches_oversized_snapshot(self):
		snapshot = self.bridge.ClipboardSnapshot(None, True, False)
		capturedText = "large terminal snapshot"
		capturedHash = hashlib.sha256(capturedText.encode("utf-8")).hexdigest()
		with patch.object(self.bridge.api, "getClipData", return_value=capturedText):
			with patch.object(self.bridge._user32, "OpenClipboard", return_value=True):
				with patch.object(self.bridge._user32, "EmptyClipboard", return_value=True):
					with patch.object(self.bridge._user32, "CloseClipboard", return_value=True):
						self.assertTrue(
							snapshot.restoreIfUnchanged(capturedHash=capturedHash),
						)


if __name__ == "__main__":
	unittest.main()
