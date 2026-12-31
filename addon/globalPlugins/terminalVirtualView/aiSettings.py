# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

import threading

import addonHandler
import config
import gui
from gui import guiHelper, settingsDialogs
import ui
import wx

from .aiCredentials import deleteApiKey, loadApiKey, saveApiKey
from .aiProviders import (
	DEFAULT_MODELS,
	PROVIDER_GOOGLE,
	PROVIDER_GROQ,
	PROVIDER_LABELS,
	askAI,
)


addonHandler.initTranslation()


CONFIG_SECTION = "accessibleTerminalViewerAI"
_PROVIDERS = (PROVIDER_GROQ, PROVIDER_GOOGLE)
_CONFIG_SPEC = {
	"provider": f"string(default='{PROVIDER_GROQ}')",
	"groqModel": f"string(default='{DEFAULT_MODELS[PROVIDER_GROQ]}')",
	"googleModel": f"string(default='{DEFAULT_MODELS[PROVIDER_GOOGLE]}')",
	"maximumContextCharacters": "integer(default=12000, min=4000, max=120000)",
	"redactSecrets": "boolean(default=true)",
	"allowCommandSuggestions": "boolean(default=true)",
	"allowCommandExecution": "boolean(default=false)",
}
config.conf.spec[CONFIG_SECTION] = _CONFIG_SPEC


def getAISettings():
	settings = config.conf[CONFIG_SECTION]
	provider = settings["provider"]
	if provider not in _PROVIDERS:
		provider = PROVIDER_GROQ
	modelKey = "googleModel" if provider == PROVIDER_GOOGLE else "groqModel"
	model = settings[modelKey]
	if model != DEFAULT_MODELS[provider]:
		model = DEFAULT_MODELS[provider]
	return {
		"provider": provider,
		"model": model,
		"maximumContextCharacters": int(settings["maximumContextCharacters"]),
		"redactSecrets": bool(settings["redactSecrets"]),
		"allowCommandSuggestions": bool(settings["allowCommandSuggestions"]),
		"allowCommandExecution": bool(settings["allowCommandExecution"]),
	}


class AccessibleTerminalViewerAISettingsPanel(settingsDialogs.SettingsPanel):
	title = _("AccessibleTerminalViewer AI")

	def makeSettings(self, settingsSizer):
		helper = guiHelper.BoxSizerHelper(self, sizer=settingsSizer)
		current = getAISettings()

		self.provider = helper.addLabeledControl(
			_("AI &provider:"),
			wx.Choice,
			choices=[_(PROVIDER_LABELS[provider]) for provider in _PROVIDERS],
		)
		self.provider.SetSelection(_PROVIDERS.index(current["provider"]))

		self.groqKey = helper.addLabeledControl(
			_("New &Groq API key (leave blank to keep the saved key):"),
			wx.TextCtrl,
			style=wx.TE_PASSWORD,
		)
		self.googleKey = helper.addLabeledControl(
			_("New &Google Gemini API key (leave blank to keep the saved key):"),
			wx.TextCtrl,
			style=wx.TE_PASSWORD,
		)
		self.keyStatus = helper.addItem(wx.StaticText(self, label=""))
		self._refreshKeyStatus()

		keyButtons = wx.BoxSizer(wx.HORIZONTAL)
		self.testButton = wx.Button(self, label=_("&Test selected provider"))
		self.clearButton = wx.Button(self, label=_("C&lear selected provider key"))
		keyButtons.Add(self.testButton, flag=wx.RIGHT, border=8)
		keyButtons.Add(self.clearButton)
		helper.addItem(keyButtons)
		self.testButton.Bind(wx.EVT_BUTTON, self._onTest)
		self.clearButton.Bind(wx.EVT_BUTTON, self._onClear)

		self.maximumContextCharacters = helper.addLabeledControl(
			_("&Maximum terminal context characters:"),
			wx.SpinCtrl,
			min=4000,
			max=120000,
			initial=current["maximumContextCharacters"],
		)
		self.redactSecrets = helper.addItem(
			wx.CheckBox(self, label=_("&Redact likely secrets before sending terminal output")),
		)
		self.redactSecrets.SetValue(current["redactSecrets"])
		self.allowCommandSuggestions = helper.addItem(
			wx.CheckBox(self, label=_("Allow AI command &suggestions")),
		)
		self.allowCommandSuggestions.SetValue(current["allowCommandSuggestions"])
		self.allowCommandExecution = helper.addItem(
			wx.CheckBox(
				self,
				label=_(
					"Allow reviewed commands to be inserted or &executed in the original terminal",
				),
			),
		)
		self.allowCommandExecution.SetValue(current["allowCommandExecution"])
		helper.addItem(
			wx.StaticText(
				self,
				label=_(
					"Terminal output and chat messages are sent to the selected provider. "
					"Google's free tier may use submitted content to improve its products.",
				),
			),
		)

	def _selectedProvider(self):
		selection = self.provider.GetSelection()
		return _PROVIDERS[selection] if selection != wx.NOT_FOUND else PROVIDER_GROQ

	def _enteredKey(self, provider):
		field = self.googleKey if provider == PROVIDER_GOOGLE else self.groqKey
		return field.GetValue().strip()

	def _refreshKeyStatus(self):
		statuses = []
		for provider in _PROVIDERS:
			try:
				saved = bool(loadApiKey(provider))
			except OSError:
				saved = False
			statuses.append(
				_("{provider}: {status}").format(
					provider=_(PROVIDER_LABELS[provider]),
					status=_("key saved") if saved else _("no key saved"),
				),
			)
		self.keyStatus.SetLabel("; ".join(statuses))

	def _onClear(self, event):
		provider = self._selectedProvider()
		if gui.messageBox(
			_("Remove the saved API key for {provider}?").format(
				provider=_(PROVIDER_LABELS[provider]),
			),
			_("Clear API key"),
			wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING,
			self,
		) != wx.YES:
			return
		try:
			deleteApiKey(provider)
		except OSError as error:
			gui.messageBox(
				_("The API key could not be removed: {error}").format(error=error),
				_("AccessibleTerminalViewer AI"),
				wx.OK | wx.ICON_ERROR,
				self,
			)
			return
		self._refreshKeyStatus()
		ui.message(_("API key removed."))

	def _onTest(self, event):
		provider = self._selectedProvider()
		try:
			apiKey = self._enteredKey(provider) or loadApiKey(provider)
		except OSError as error:
			gui.messageBox(
				_("The saved API key could not be read: {error}").format(error=error),
				_("AccessibleTerminalViewer AI"),
				wx.OK | wx.ICON_ERROR,
				self,
			)
			return
		if not apiKey:
			gui.messageBox(
				_("Enter or save an API key for the selected provider first."),
				_("AccessibleTerminalViewer AI"),
				wx.OK | wx.ICON_ERROR,
				self,
			)
			return
		self.testButton.Enable(False)
		ui.message(_("Testing the AI provider."))

		def worker():
			try:
				askAI(
					provider,
					apiKey,
					DEFAULT_MODELS[provider],
					"Connection test",
					"AccessibleTerminalViewer provider connection test.",
					[],
					"Reply briefly that the connection works. Do not suggest commands.",
				)
			except Exception as error:
				wx.CallAfter(self._testFinished, str(error))
				return
			wx.CallAfter(self._testFinished, None)

		threading.Thread(
			target=worker,
			name="AccessibleTerminalViewerAIConnectionTest",
			daemon=True,
		).start()

	def _testFinished(self, error):
		try:
			self.testButton.Enable(True)
		except RuntimeError:
			return
		if error:
			gui.messageBox(
				_("The provider test failed: {error}").format(error=error),
				_("AccessibleTerminalViewer AI"),
				wx.OK | wx.ICON_ERROR,
				self,
			)
			return
		ui.message(_("The AI provider connection works."))

	def onSave(self):
		provider = self._selectedProvider()
		settings = config.conf[CONFIG_SECTION]
		settings["provider"] = provider
		settings["groqModel"] = DEFAULT_MODELS[PROVIDER_GROQ]
		settings["googleModel"] = DEFAULT_MODELS[PROVIDER_GOOGLE]
		settings["maximumContextCharacters"] = self.maximumContextCharacters.GetValue()
		settings["redactSecrets"] = self.redactSecrets.GetValue()
		settings["allowCommandSuggestions"] = self.allowCommandSuggestions.GetValue()
		settings["allowCommandExecution"] = self.allowCommandExecution.GetValue()
		for currentProvider in _PROVIDERS:
			apiKey = self._enteredKey(currentProvider)
			if apiKey:
				saveApiKey(currentProvider, apiKey)
