# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

import ctypes
import unicodedata

import keyboardHandler
import winUser


class TerminalExecutionError(RuntimeError):
	pass


def validateCommand(command):
	command = command.strip()
	if not command:
		raise TerminalExecutionError("The command is empty.")
	if len(command) > 4096:
		raise TerminalExecutionError("The command is too long.")
	if any(character in command for character in "\r\n\0"):
		raise TerminalExecutionError("Multiline commands are not supported.")
	if any(
		ord(character) < 32
		or unicodedata.category(character).startswith("C")
		or unicodedata.category(character) in ("Zl", "Zp")
		for character in command
	):
		raise TerminalExecutionError("The command contains hidden control characters.")
	return command


def _unicodeInputs(text):
	inputs = []
	encoded = text.encode("utf-16-le")
	for index in range(0, len(encoded), 2):
		codeUnit = int.from_bytes(encoded[index:index + 2], "little")
		keyDown = winUser.Input(type=winUser.INPUT_KEYBOARD)
		keyDown.ii.ki.wScan = codeUnit
		keyDown.ii.ki.dwFlags = winUser.KEYEVENTF_UNICODE
		inputs.append(keyDown)
		keyUp = winUser.Input(type=winUser.INPUT_KEYBOARD)
		keyUp.ii.ki.wScan = codeUnit
		keyUp.ii.ki.dwFlags = winUser.KEYEVENTF_UNICODE | winUser.KEYEVENTF_KEYUP
		inputs.append(keyUp)
	return inputs


def _sendInputs(inputs):
	for index in range(0, len(inputs), 128):
		batch = inputs[index:index + 128]
		array = (winUser.Input * len(batch))(*batch)
		sent = winUser.user32.SendInput(
			len(batch),
			array,
			ctypes.sizeof(winUser.Input),
		)
		if sent != len(batch):
			raise TerminalExecutionError(
				"Windows blocked command input. The terminal may be running with higher privileges.",
			)


def focusAndSendCommand(windowHandle, command, execute):
	command = validateCommand(command)
	if not windowHandle or not winUser.isWindow(windowHandle):
		raise TerminalExecutionError("The original terminal window is no longer available.")
	winUser.setForegroundWindow(windowHandle)
	if winUser.getForegroundWindow() != windowHandle:
		raise TerminalExecutionError("The original terminal could not be focused.")
	with keyboardHandler.ignoreInjection():
		_sendInputs(_unicodeInputs(command))
	if execute:
		keyboardHandler.KeyboardInputGesture.fromName("enter").send()
