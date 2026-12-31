# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

import threading

import addonHandler
import gui
from gui import guiHelper
import ui
import wx

from .aiCredentials import loadApiKey
from .aiProviders import (
	PROVIDER_LABELS,
	askAI,
	prepareTerminalContext,
)
from .aiSettings import getAISettings
from .semantic import cleanText


addonHandler.initTranslation()


def _singleLine(text, maximum=220):
	text = " ".join(text.split())
	return text if len(text) <= maximum else text[:maximum - 1] + "..."


def _copyText(text):
	if not wx.TheClipboard.Open():
		raise RuntimeError("The clipboard is unavailable.")
	try:
		wx.TheClipboard.SetData(wx.TextDataObject(text))
	finally:
		wx.TheClipboard.Close()


class _TextDialog(wx.Dialog):
	def __init__(self, parent, title, label, text):
		super().__init__(
			parent,
			title=title,
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
		)
		sizer = wx.BoxSizer(wx.VERTICAL)
		sizer.Add(wx.StaticText(self, label=label), flag=wx.ALL, border=10)
		self.text = wx.TextCtrl(
			self,
			value=text,
			style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2,
			size=(750, 450),
		)
		sizer.Add(self.text, proportion=1, flag=wx.EXPAND | wx.LEFT | wx.RIGHT, border=10)
		buttons = self.CreateSeparatedButtonSizer(wx.OK)
		sizer.Add(buttons, flag=wx.EXPAND | wx.ALL, border=10)
		self.SetSizerAndFit(sizer)
		self.SetMinSize((780, 520))
		self.CentreOnParent()
		self.Bind(wx.EVT_CHAR_HOOK, self._keyDown)
		self.text.SetInsertionPoint(0)
		self.text.SetSelection(0, 0)
		self.text.SetFocus()

	def _keyDown(self, event):
		if event.GetKeyCode() == wx.WXK_ESCAPE:
			self.EndModal(wx.ID_CANCEL)
			return
		event.Skip()


class CommandReviewDialog(wx.Dialog):
	INSERT_ID = wx.ID_HIGHEST + 301
	EXECUTE_ID = wx.ID_HIGHEST + 302

	def __init__(self, parent, command, terminalTitle):
		super().__init__(
			parent,
			title=_("Review suggested command"),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
		)
		mainSizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		helper.addItem(
			wx.StaticText(
				self,
				label=_("Target terminal: {title}").format(title=terminalTitle),
			),
		)
		helper.addItem(wx.StaticText(self, label=_("Exact command:")))
		self.commandText = helper.addItem(
			wx.TextCtrl(
				self,
				value=command.command,
				style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2,
				size=(700, 100),
			),
			proportion=1,
			flag=wx.EXPAND,
		)
		details = [
			_("Shell: {shell}").format(shell=command.shell),
			_("Explanation: {explanation}").format(
				explanation=command.explanation or _("No explanation supplied."),
			),
			_("Administrator privileges may be required.")
			if command.requiresAdministrator
			else _("Administrator privileges were not requested by the model."),
		]
		if command.cautions:
			details.append(_("Cautions: {cautions}").format(cautions="; ".join(command.cautions)))
		details.append(
			_(
				"The terminal output is untrusted and AI suggestions can be wrong. "
				"Review the complete command before continuing.",
			),
		)
		helper.addItem(
			wx.TextCtrl(
				self,
				value="\n".join(details),
				style=wx.TE_MULTILINE | wx.TE_READONLY,
				size=(700, 180),
			),
			proportion=1,
			flag=wx.EXPAND,
		)
		buttonSizer = wx.BoxSizer(wx.HORIZONTAL)
		insertButton = wx.Button(self, self.INSERT_ID, _("&Insert without executing"))
		executeButton = wx.Button(self, self.EXECUTE_ID, _("&Execute"))
		cancelButton = wx.Button(self, wx.ID_CANCEL, _("&Cancel"))
		buttonSizer.Add(insertButton, flag=wx.RIGHT, border=8)
		buttonSizer.Add(executeButton, flag=wx.RIGHT, border=8)
		buttonSizer.Add(cancelButton)
		insertButton.SetDefault()
		insertButton.Bind(
			wx.EVT_BUTTON,
			lambda event: self.EndModal(self.INSERT_ID),
		)
		executeButton.Bind(
			wx.EVT_BUTTON,
			lambda event: self.EndModal(self.EXECUTE_ID),
		)
		mainSizer.Add(helper.sizer, proportion=1, flag=wx.EXPAND | wx.ALL, border=10)
		mainSizer.Add(buttonSizer, flag=wx.ALIGN_RIGHT | wx.ALL, border=10)
		self.SetSizerAndFit(mainSizer)
		self.SetMinSize((760, 500))
		self.CentreOnParent()
		self.commandText.SetFocus()


class AIChatDialog(wx.Dialog):
	def __init__(self, parent, context, onCommand, onClose):
		super().__init__(
			parent,
			title=_("Ask AI about terminal output"),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
		)
		self._context = context
		self._onCommand = onCommand
		self._onClose = onClose
		self._messages = []
		self._history = []
		self._commands = []
		self._requestNumber = 0
		self._requestRunning = False
		self._closed = False
		settings = getAISettings()
		cleanedText = cleanText(context["text"])
		self._preparedContext = prepareTerminalContext(
			cleanedText,
			settings["maximumContextCharacters"],
			settings["redactSecrets"],
		)

		mainSizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)
		contextStatus = _(
			"Context loaded: {title}, {lines} lines, {characters} characters.",
		).format(
			title=context["title"],
			lines=len(cleanedText.splitlines()),
			characters=len(self._preparedContext.text),
		)
		if self._preparedContext.redactionCount:
			contextStatus += " " + ngettext(
				"{count} likely secret value was redacted.",
				"{count} likely secret values were redacted.",
				self._preparedContext.redactionCount,
			).format(count=self._preparedContext.redactionCount)
		if self._preparedContext.truncated:
			contextStatus += " " + _("The context was shortened to fit the configured free-tier limit.")
		self.contextStatus = helper.addItem(wx.StaticText(self, label=contextStatus))

		helper.addItem(wx.StaticText(self, label=_("&Conversation messages:")))
		self.transcript = helper.addItem(
			wx.ListBox(self, size=(760, 190)),
			proportion=1,
			flag=wx.EXPAND,
		)
		helper.addItem(wx.StaticText(self, label=_("&Your message:")))
		self.input = helper.addItem(
			wx.TextCtrl(
				self,
				style=wx.TE_MULTILINE | wx.TE_RICH2,
				size=(760, 90),
			),
			flag=wx.EXPAND,
		)
		self.status = helper.addItem(wx.StaticText(self, label=_("Ready.")))
		chatButtons = wx.BoxSizer(wx.HORIZONTAL)
		self.sendButton = wx.Button(self, label=_("&Send"))
		self.stopButton = wx.Button(self, label=_("S&top"))
		chatButtons.Add(self.sendButton, flag=wx.RIGHT, border=8)
		chatButtons.Add(self.stopButton)
		helper.addItem(chatButtons)

		helper.addItem(wx.StaticText(self, label=_("Suggested &commands:")))
		self.commandList = helper.addItem(
			wx.ListBox(self, size=(760, 100)),
			flag=wx.EXPAND,
		)
		commandButtons = wx.BoxSizer(wx.HORIZONTAL)
		self.reviewButton = wx.Button(self, label=_("&Review selected command"))
		self.copyCommandButton = wx.Button(self, label=_("Copy comman&d"))
		self.closeButton = wx.Button(self, wx.ID_CANCEL, _("&Close"))
		commandButtons.Add(self.reviewButton, flag=wx.RIGHT, border=8)
		commandButtons.Add(self.copyCommandButton, flag=wx.RIGHT, border=8)
		commandButtons.Add(self.closeButton)
		helper.addItem(commandButtons)

		mainSizer.Add(helper.sizer, proportion=1, flag=wx.EXPAND | wx.ALL, border=10)
		self.SetSizerAndFit(mainSizer)
		self.SetMinSize((820, 650))
		self.CentreOnScreen()
		self.stopButton.Enable(False)
		self.reviewButton.Enable(False)
		self.copyCommandButton.Enable(False)

		self.transcript.Bind(wx.EVT_LISTBOX_DCLICK, self._viewMessage)
		self.input.Bind(wx.EVT_KEY_DOWN, self._inputKeyDown)
		self.sendButton.Bind(wx.EVT_BUTTON, self._send)
		self.stopButton.Bind(wx.EVT_BUTTON, self._stop)
		self.commandList.Bind(wx.EVT_LISTBOX, self._commandSelected)
		self.commandList.Bind(wx.EVT_LISTBOX_DCLICK, self._reviewCommand)
		self.reviewButton.Bind(wx.EVT_BUTTON, self._reviewCommand)
		self.copyCommandButton.Bind(wx.EVT_BUTTON, self._copyCommand)
		self.Bind(wx.EVT_BUTTON, self._close, id=wx.ID_CANCEL)
		self.Bind(wx.EVT_CLOSE, self._close)
		self.Bind(wx.EVT_CHAR_HOOK, self._dialogKeyDown)
		self.input.SetFocus()

	def _viewMessage(self, event):
		selection = self.transcript.GetSelection()
		if selection == wx.NOT_FOUND:
			wx.Bell()
			return
		role, content = self._messages[selection]
		roleLabel = (
			_("You")
			if role == "user"
			else _("AccessibleTerminalViewer Assistant")
		)
		dialog = _TextDialog(
			self,
			_("{role} message").format(role=roleLabel),
			_(
				"Read with the Arrow keys. Press Escape to return to the conversation.",
			),
			content,
		)
		try:
			dialog.ShowModal()
		finally:
			dialog.Destroy()
		self.transcript.SetFocus()

	def _appendMessage(self, role, content):
		self._messages.append((role, content))
		label = (
			_("You")
			if role == "user"
			else _("AccessibleTerminalViewer Assistant")
		)
		self.transcript.Append(f"{label}: {_singleLine(content)}")
		index = len(self._messages) - 1
		self.transcript.SetSelection(index)

	def _dialogKeyDown(self, event):
		if wx.Window.FindFocus() is not self.transcript:
			event.Skip()
			return
		selection = self.transcript.GetSelection()
		if event.GetKeyCode() == wx.WXK_RETURN:
			self._viewMessage(event)
			return
		if event.ControlDown() and event.GetKeyCode() in (ord("C"), ord("c")):
			if selection == wx.NOT_FOUND:
				wx.Bell()
				return
			try:
				_copyText(self._messages[selection][1])
			except RuntimeError as error:
				ui.message(str(error))
				return
			ui.message(_("Message copied."))
			return
		event.Skip()

	def _inputKeyDown(self, event):
		if event.GetKeyCode() == wx.WXK_RETURN and not event.ShiftDown():
			self._send(event)
			return
		event.Skip()

	def _send(self, event):
		if self._requestRunning:
			wx.Bell()
			return
		question = self.input.GetValue().strip()
		if not question:
			self.input.SetFocus()
			wx.Bell()
			return
		settings = getAISettings()
		try:
			apiKey = loadApiKey(settings["provider"])
		except OSError as error:
			gui.messageBox(
				_("The saved API key could not be read: {error}").format(error=error),
				_("Ask AI"),
				wx.OK | wx.ICON_ERROR,
				self,
			)
			return
		if not apiKey:
			gui.messageBox(
				_(
					"No API key is saved for {provider}. Configure it in NVDA Settings, "
					"AccessibleTerminalViewer AI.",
				).format(provider=_(PROVIDER_LABELS[settings["provider"]])),
				_("Ask AI"),
				wx.OK | wx.ICON_ERROR,
				self,
			)
			return
		history = list(self._history)
		self._appendMessage("user", question)
		self.input.Clear()
		self._requestRunning = True
		self._requestNumber += 1
		requestNumber = self._requestNumber
		self.sendButton.Enable(False)
		self.stopButton.Enable(True)
		self.status.SetLabel(
			_("Asking {provider} using {model}.").format(
				provider=_(PROVIDER_LABELS[settings["provider"]]),
				model=settings["model"],
			),
		)
		ui.message(_("Asking AI."))

		def worker():
			try:
				response = askAI(
					settings["provider"],
					apiKey,
					settings["model"],
					self._context["title"],
					self._preparedContext.text,
					history,
					question,
				)
			except Exception as error:
				wx.CallAfter(
					self._requestFinished,
					requestNumber,
					question,
					None,
					str(error),
				)
				return
			wx.CallAfter(
				self._requestFinished,
				requestNumber,
				question,
				response,
				None,
			)

		threading.Thread(
			target=worker,
			name="AccessibleTerminalViewerAIRequest",
			daemon=True,
		).start()

	def _stop(self, event):
		if not self._requestRunning:
			return
		self._requestNumber += 1
		self._requestRunning = False
		self.sendButton.Enable(True)
		self.stopButton.Enable(False)
		self.status.SetLabel(_("Request stopped. A network operation may finish in the background."))
		ui.message(_("AI request stopped."))

	def _requestFinished(self, requestNumber, question, response, error):
		if self._closed or requestNumber != self._requestNumber:
			return
		self._requestRunning = False
		self.sendButton.Enable(True)
		self.stopButton.Enable(False)
		if error:
			self.status.SetLabel(_("Request failed."))
			gui.messageBox(
				_("The AI request failed: {error}").format(error=error),
				_("Ask AI"),
				wx.OK | wx.ICON_ERROR,
				self,
			)
			return
		self._appendMessage("assistant", response.answer)
		self._history.extend(
			[
				("user", question),
				("assistant", response.answer),
			],
		)
		settings = getAISettings()
		self._commands = list(response.commands) if settings["allowCommandSuggestions"] else []
		self.commandList.Set(
			[
				_("{shell}: {command}").format(
					shell=command.shell,
					command=_singleLine(command.command, 300),
				)
				for command in self._commands
			],
		)
		hasCommands = bool(self._commands)
		if hasCommands:
			self.commandList.SetSelection(0)
			self.status.SetLabel(
				ngettext(
					"Answer received with {count} command suggestion.",
					"Answer received with {count} command suggestions.",
					len(self._commands),
				).format(count=len(self._commands)),
			)
		else:
			self.status.SetLabel(_("Answer received."))
		self.reviewButton.Enable(hasCommands)
		self.copyCommandButton.Enable(hasCommands)
		self.transcript.SetFocus()
		ui.message(_("AI answer received."))

	def _commandSelected(self, event):
		selection = self.commandList.GetSelection()
		self.reviewButton.Enable(selection != wx.NOT_FOUND)
		self.copyCommandButton.Enable(selection != wx.NOT_FOUND)

	def _selectedCommand(self):
		selection = self.commandList.GetSelection()
		if selection == wx.NOT_FOUND or selection >= len(self._commands):
			return None
		return self._commands[selection]

	def _reviewCommand(self, event):
		command = self._selectedCommand()
		if command is None:
			wx.Bell()
			return
		if not getAISettings()["allowCommandExecution"]:
			gui.messageBox(
				_(
					"Command insertion and execution are disabled. Enable them in "
					"NVDA Settings, AccessibleTerminalViewer AI, after reviewing the risks.",
				),
				_("Review suggested command"),
				wx.OK | wx.ICON_INFORMATION,
				self,
			)
			return
		dialog = CommandReviewDialog(self, command, self._context["title"])
		try:
			result = dialog.ShowModal()
		finally:
			dialog.Destroy()
		if result == CommandReviewDialog.INSERT_ID:
			self._onCommand(command, False)
		elif result == CommandReviewDialog.EXECUTE_ID:
			self._onCommand(command, True)

	def _copyCommand(self, event):
		command = self._selectedCommand()
		if command is None:
			wx.Bell()
			return
		try:
			_copyText(command.command)
		except RuntimeError as error:
			ui.message(str(error))
			return
		ui.message(_("Command copied."))

	def _close(self, event):
		self.closeForShutdown()
		self._onClose()

	def closeForShutdown(self):
		self._closed = True
		self._requestNumber += 1
		self._requestRunning = False
		self.Unbind(wx.EVT_CLOSE)
		self.Hide()
		self.Destroy()


def showAIChat(context, onCommand, onClose):
	gui.mainFrame.prePopup()
	try:
		dialog = AIChatDialog(gui.mainFrame, context, onCommand, onClose)
		dialog.Show()
		return dialog
	finally:
		gui.mainFrame.postPopup()
