# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

from ctypes import create_unicode_buffer, windll
import os
import threading

from logHandler import log


class SoundPlayer:
	def __init__(self, soundDirectory):
		self._soundDirectory = soundDirectory
		self._alias = "accessibleTerminalViewerSound"
		self._lock = threading.Lock()

	def play(self, fileName):
		path = os.path.join(self._soundDirectory, fileName)
		if not os.path.isfile(path):
			log.error("AccessibleTerminalViewer sound file is missing: %s", path)
			return
		with self._lock:
			self._send(f"close {self._alias}", reportError=False)
			if not self._send(f'open "{path}" type mpegvideo alias {self._alias}'):
				return
			self._send(f"play {self._alias} from 0")

	def terminate(self):
		with self._lock:
			self._send(f"close {self._alias}", reportError=False)

	def _send(self, command, reportError=True):
		errorCode = windll.winmm.mciSendStringW(command, None, 0, None)
		if not errorCode:
			return True
		if reportError:
			errorMessage = create_unicode_buffer(256)
			windll.winmm.mciGetErrorStringW(errorCode, errorMessage, len(errorMessage))
			log.error(
				"Unable to play AccessibleTerminalViewer sound: %s",
				errorMessage.value or errorCode,
			)
		return False
