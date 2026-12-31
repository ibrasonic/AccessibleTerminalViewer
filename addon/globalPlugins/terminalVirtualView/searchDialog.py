# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

import addonHandler
import gui
from gui import guiHelper
import wx

from .semantic import findSearchMatches


addonHandler.initTranslation()


class SearchDialog(wx.Dialog):
	def __init__(self, parent, text, onActivate, onClose):
		super().__init__(
			parent,
			title=_("Find in terminal output"),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
		)
		self._text = text
		self._matches = []
		self._onActivate = onActivate
		self._onClose = onClose
		mainSizer = wx.BoxSizer(wx.VERTICAL)
		helper = guiHelper.BoxSizerHelper(self, orientation=wx.VERTICAL)

		helper.addItem(
			wx.StaticText(self, label=_("&Search keyword or text:")),
		)
		self.keyword = helper.addItem(wx.TextCtrl(self, size=(600, -1)))
		self.status = helper.addItem(wx.StaticText(self, label=_("Type to search.")))
		helper.addItem(
			wx.StaticText(self, label=_("Search &results:")),
		)
		self.results = helper.addItem(
			wx.ListBox(self, size=(600, 280)),
			proportion=1,
			flag=wx.EXPAND,
		)

		buttonSizer = self.CreateSeparatedButtonSizer(wx.OK | wx.CANCEL)
		mainSizer.Add(helper.sizer, proportion=1, flag=wx.EXPAND | wx.ALL, border=10)
		mainSizer.Add(buttonSizer, flag=wx.EXPAND | wx.ALL, border=10)
		self.SetSizerAndFit(mainSizer)
		self.SetMinSize((650, 450))
		self.CentreOnScreen()

		self.goButton = self.FindWindowById(wx.ID_OK)
		self.goButton.SetLabel(_("&Go to result"))
		self.goButton.Enable(False)
		self.goButton.SetDefault()
		self.Bind(wx.EVT_TEXT, self._handleTextChanged, self.keyword)
		self.Bind(wx.EVT_KEY_DOWN, self._handleKeywordKeyDown, self.keyword)
		self.Bind(wx.EVT_LISTBOX_DCLICK, self._handleActivate, self.results)
		self.Bind(wx.EVT_BUTTON, self._handleActivate, id=wx.ID_OK)
		self.Bind(wx.EVT_BUTTON, self._handleClose, id=wx.ID_CANCEL)
		self.Bind(wx.EVT_CLOSE, self._handleClose)
		self.keyword.SetFocus()

	def _handleTextChanged(self, event):
		keyword = self.keyword.GetValue().strip()
		self._matches = findSearchMatches(self._text, keyword)
		labels = [
			_("Line {lineNumber}: {line}").format(
				lineNumber=match["lineNumber"],
				line=match["line"],
			)
			for match in self._matches
		]
		self.results.Set(labels)
		if labels:
			self.results.SetSelection(0)
			self.status.SetLabel(
				ngettext("{count} result", "{count} results", len(labels)).format(
					count=len(labels),
				),
			)
		elif keyword:
			self.status.SetLabel(_("No results."))
		else:
			self.status.SetLabel(_("Type to search."))
		self.goButton.Enable(bool(labels))
		event.Skip()

	def _handleKeywordKeyDown(self, event):
		if event.GetKeyCode() == wx.WXK_DOWN and self._matches:
			self.results.SetFocus()
			self.results.SetSelection(0)
			return
		event.Skip()

	def _handleActivate(self, event):
		selection = self.results.GetSelection()
		if selection == wx.NOT_FOUND or not self._matches:
			wx.Bell()
			return
		keyword = self.keyword.GetValue().strip()
		matches = self._matches
		self._finish()
		self._onActivate(keyword, matches, selection)

	def _handleClose(self, event):
		self._finish()
		self._onClose()

	def _finish(self):
		self.Unbind(wx.EVT_CLOSE)
		self.Hide()
		self.Destroy()


def showSearchDialog(text, onActivate, onClose):
	gui.mainFrame.prePopup()
	try:
		dialog = SearchDialog(gui.mainFrame, text, onActivate, onClose)
		dialog.Show()
		return dialog
	finally:
		gui.mainFrame.postPopup()
