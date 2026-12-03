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


class DetectionResultsDialog(wx.SingleChoiceDialog):
	def __init__(self, parent, results, onSelect, onClose):
		self._results = results
		self._onSelect = onSelect
		self._onClose = onClose
		choices = [
			_("{number}. {line}").format(number=index + 1, line=result["line"])
			for index, result in enumerate(results)
		]
		super().__init__(
			parent,
			_("Select a detected result to open in the terminal viewer."),
			_("Detected terminal results"),
			choices,
		)
		self.Bind(wx.EVT_BUTTON, self._handleOk, id=wx.ID_OK)
		self.Bind(wx.EVT_BUTTON, self._handleClose, id=wx.ID_CANCEL)
		self.Bind(wx.EVT_CLOSE, self._handleClose)

	def _handleOk(self, event):
		selection = self.GetSelection()
		if selection == wx.NOT_FOUND:
			wx.Bell()
			return
		result = self._results[selection]
		self._finish()
		self._onSelect(result)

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


def showDetectionResults(results, onSelect, onClose):
	gui.mainFrame.prePopup()
	try:
		dialog = DetectionResultsDialog(
			gui.mainFrame,
			results,
			onSelect,
			onClose,
		)
		dialog.Show()
		return dialog
	finally:
		gui.mainFrame.postPopup()
