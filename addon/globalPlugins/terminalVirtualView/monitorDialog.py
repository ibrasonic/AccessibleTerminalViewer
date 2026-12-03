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
	def __init__(self, parent):
		super().__init__(
			parent,
			title=_("Monitor terminal output"),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
		)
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


def showMonitorDialog():
	gui.mainFrame.prePopup()
	try:
		dialog = MonitorDialog(gui.mainFrame)
		try:
			if dialog.ShowModal() != wx.ID_OK:
				return None
			return dialog.getOptions()
		finally:
			dialog.Destroy()
	finally:
		gui.mainFrame.postPopup()


def chooseDetectionResult(results):
	choices = [
		_("{number}. {line}").format(number=index + 1, line=result["line"])
		for index, result in enumerate(results)
	]
	gui.mainFrame.prePopup()
	try:
		dialog = wx.SingleChoiceDialog(
			gui.mainFrame,
			_("Select a detected result to open in the terminal viewer."),
			_("Detected terminal results"),
			choices,
		)
		try:
			if dialog.ShowModal() != wx.ID_OK:
				return None
			return results[dialog.GetSelection()]
		finally:
			dialog.Destroy()
	finally:
		gui.mainFrame.postPopup()
