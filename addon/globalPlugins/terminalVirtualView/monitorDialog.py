# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

import addonHandler
import gui
from gui import guiHelper
import wx

addonHandler.initTranslation()


LIFETIME_FIRST = "first"
LIFETIME_CONTINUOUS = "continuous"


class MonitorDialog(wx.Dialog):
	def __init__(self, parent, onSubmit, onClose):
		super().__init__(
			parent,
			title=_("Monitor terminal output"),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
		)
		self._onSubmit = onSubmit
		self._onClose = onClose
		mainSizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)

		helper.addItem(
			wx.StaticText(
				self,
				label=_("Keyword, line, or text to detect:"),
			),
		)
		self.keyword = helper.addItem(wx.TextCtrl(self, size=(500, -1)))

		helper.addItem(
			wx.StaticText(self, label=_("Monitoring lifetime:")),
		)
		self.lifetime = helper.addItem(
			wx.Choice(
				self,
				choices=[
					_("Stop after the first detection"),
					_("Continue and collect results until stopped"),
				],
			),
		)
		self.lifetime.SetSelection(0)

		self.showAutomatically = helper.addItem(
			wx.CheckBox(
				self,
				label=_("&Show the viewer automatically on the first detection"),
			),
		)

		buttonSizer = self.CreateSeparatedButtonSizer(wx.OK | wx.CANCEL)
		mainSizer.Add(helper.sizer, proportion=1, flag=wx.EXPAND | wx.ALL, border=10)
		mainSizer.Add(buttonSizer, flag=wx.EXPAND | wx.ALL, border=10)
		self.SetSizerAndFit(mainSizer)
		self.CentreOnScreen()
		self.Bind(wx.EVT_BUTTON, self._handleOk, id=wx.ID_OK)
		self.Bind(wx.EVT_BUTTON, self._handleClose, id=wx.ID_CANCEL)
		self.Bind(wx.EVT_CLOSE, self._handleClose)
		self.keyword.SetFocus()

	def getOptions(self):
		lifetime = (
			LIFETIME_CONTINUOUS
			if self.lifetime.GetSelection() == 1
			else LIFETIME_FIRST
		)
		return {
			"keyword": self.keyword.GetValue().strip(),
			"lifetime": lifetime,
			"showAutomatically": self.showAutomatically.IsChecked(),
		}

	def _handleOk(self, event):
		options = self.getOptions()
		if not options["keyword"]:
			self.keyword.SetFocus()
			wx.Bell()
			return
		self._finish()
		self._onSubmit(options)

	def _handleClose(self, event):
		self._finish()
		self._onClose()

	def _finish(self):
		self.Unbind(wx.EVT_CLOSE)
		self.Hide()
		self.Destroy()


class DetectionResultsDialog(wx.Dialog):
	def __init__(
		self,
		parent,
		results,
		content,
		keyword,
		onOpenViewer,
		onClose,
		autoFocusContent=False,
	):
		super().__init__(
			parent,
			title=_("Detected terminal results"),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
			size=(900, 600),
		)
		self._results = results
		self._content = content
		self._keyword = keyword
		self._onOpenViewer = onOpenViewer
		self._onClose = onClose
		choices = [
			_("{number}. {line}").format(number=index + 1, line=result["line"])
			for index, result in enumerate(results)
		]
		mainSizer = wx.BoxSizer(wx.VERTICAL)
		contentSizer = wx.BoxSizer(wx.HORIZONTAL)

		resultsPanel = wx.Panel(self)
		resultsSizer = wx.BoxSizer(wx.VERTICAL)
		resultsSizer.Add(
			wx.StaticText(resultsPanel, label=_("Detected &results:")),
			flag=wx.BOTTOM,
			border=5,
		)
		self.resultsList = wx.ListBox(resultsPanel, choices=choices)
		self.resultsList.SetName(_("Detected results"))
		resultsSizer.Add(self.resultsList, proportion=1, flag=wx.EXPAND)
		resultsPanel.SetSizer(resultsSizer)

		terminalPanel = wx.Panel(self)
		terminalSizer = wx.BoxSizer(wx.VERTICAL)
		terminalSizer.Add(
			wx.StaticText(terminalPanel, label=_("Terminal &content:")),
			flag=wx.BOTTOM,
			border=5,
		)
		self.terminalContent = wx.TextCtrl(
			terminalPanel,
			value=content,
			style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL,
		)
		self.terminalContent.SetName(_("Terminal content"))
		terminalSizer.Add(self.terminalContent, proportion=1, flag=wx.EXPAND)
		terminalPanel.SetSizer(terminalSizer)

		contentSizer.Add(resultsPanel, proportion=1, flag=wx.EXPAND | wx.ALL, border=10)
		contentSizer.Add(terminalPanel, proportion=2, flag=wx.EXPAND | wx.ALL, border=10)
		mainSizer.Add(contentSizer, proportion=1, flag=wx.EXPAND)

		buttonSizer = wx.BoxSizer(wx.HORIZONTAL)
		self.focusButton = wx.Button(self, label=_("&Focus content"))
		self.openViewerButton = wx.Button(self, label=_("Open &structured viewer"))
		closeButton = wx.Button(self, wx.ID_CLOSE, _("&Close"))
		buttonSizer.Add(self.focusButton, flag=wx.RIGHT, border=5)
		buttonSizer.Add(self.openViewerButton, flag=wx.RIGHT, border=5)
		buttonSizer.Add(closeButton)
		mainSizer.Add(
			buttonSizer,
			flag=wx.ALIGN_RIGHT | wx.LEFT | wx.RIGHT | wx.BOTTOM,
			border=10,
		)

		self.SetSizer(mainSizer)
		self.CentreOnScreen()
		self._ranges = self._findResultRanges()
		self.resultsList.Bind(wx.EVT_LISTBOX, self._handleSelection)
		self.resultsList.Bind(wx.EVT_LISTBOX_DCLICK, self._handleFocusContent)
		self.resultsList.Bind(wx.EVT_CHAR_HOOK, self._handleListKey)
		self.focusButton.Bind(wx.EVT_BUTTON, self._handleFocusContent)
		self.openViewerButton.Bind(wx.EVT_BUTTON, self._handleOpenViewer)
		closeButton.Bind(wx.EVT_BUTTON, self._handleClose)
		self.Bind(wx.EVT_CLOSE, self._handleClose)
		self.resultsList.SetSelection(0)
		wx.CallAfter(self._selectCurrentResult, autoFocusContent)

	def _findResultRanges(self):
		contentFolded = self._content.casefold()
		keywordFolded = self._keyword.casefold()
		ranges = []
		searchStart = 0
		for result in self._results:
			line = result["line"].strip()
			lineFolded = line.casefold()
			lineStart = contentFolded.find(lineFolded, searchStart)
			if lineStart < 0:
				lineStart = contentFolded.find(lineFolded)
			if lineStart < 0:
				lineStart = contentFolded.find(keywordFolded, searchStart)
			if lineStart < 0:
				lineStart = contentFolded.find(keywordFolded)
			if lineStart < 0:
				ranges.append((0, 0))
				continue
			lineEnd = self._content.find("\n", lineStart)
			if lineEnd < 0:
				lineEnd = len(self._content)
			keywordStart = contentFolded.find(keywordFolded, lineStart, lineEnd)
			if keywordStart >= 0:
				ranges.append((keywordStart, keywordStart + len(self._keyword)))
			else:
				ranges.append((lineStart, lineEnd))
			searchStart = max(lineEnd, lineStart + len(line))
		return ranges

	def _handleSelection(self, event):
		self._selectCurrentResult(moveFocus=False)

	def _handleListKey(self, event):
		if event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
			self._selectCurrentResult(moveFocus=True)
			return
		event.Skip()

	def _handleFocusContent(self, event):
		self._selectCurrentResult(moveFocus=True)

	def _selectCurrentResult(self, moveFocus):
		selection = self.GetSelection()
		if selection == wx.NOT_FOUND or selection >= len(self._ranges):
			return
		start, end = self._ranges[selection]
		if moveFocus:
			self.terminalContent.SetFocus()
		self.terminalContent.SetSelection(start, end)
		self.terminalContent.ShowPosition(start)

	def GetSelection(self):
		return self.resultsList.GetSelection()

	def _handleOpenViewer(self, event):
		selection = self.GetSelection()
		if selection == wx.NOT_FOUND:
			wx.Bell()
			return
		self._onOpenViewer(self._results[selection])

	def _handleClose(self, event):
		self._finish()
		self._onClose()

	def _finish(self):
		self.Unbind(wx.EVT_CLOSE)
		self.Hide()
		self.Destroy()


def showMonitorDialog(onSubmit, onClose):
	gui.mainFrame.prePopup()
	try:
		dialog = MonitorDialog(gui.mainFrame, onSubmit, onClose)
		dialog.Show()
		return dialog
	finally:
		gui.mainFrame.postPopup()


def showDetectionResults(
	results,
	content,
	keyword,
	onOpenViewer,
	onClose,
	autoFocusContent=False,
):
	gui.mainFrame.prePopup()
	try:
		dialog = DetectionResultsDialog(
			gui.mainFrame,
			results,
			content,
			keyword,
			onOpenViewer,
			onClose,
			autoFocusContent=autoFocusContent,
		)
		dialog.Show()
		return dialog
	finally:
		gui.mainFrame.postPopup()
