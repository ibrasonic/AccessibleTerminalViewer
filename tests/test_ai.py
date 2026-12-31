import ast
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import unicodedata
import unittest
from unittest.mock import patch


ROOT = Path(__file__).parents[1]
AI_PROVIDERS_PATH = (
	ROOT
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "aiProviders.py"
)
AI_CHAT_PATH = (
	ROOT
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "aiChat.py"
)
AI_SETTINGS_PATH = (
	ROOT
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "aiSettings.py"
)
CREDENTIALS_PATH = (
	ROOT
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "aiCredentials.py"
)
EXECUTION_PATH = (
	ROOT
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "terminalExecution.py"
)
PLUGIN_PATH = (
	ROOT
	/ "addon"
	/ "globalPlugins"
	/ "terminalVirtualView"
	/ "__init__.py"
)

SPEC = importlib.util.spec_from_file_location("aiProviders", AI_PROVIDERS_PATH)
aiProviders = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(aiProviders)


def loadValidateCommand():
	tree = ast.parse(EXECUTION_PATH.read_text(encoding="utf-8"))
	errorClass = next(
		node
		for node in tree.body
		if isinstance(node, ast.ClassDef) and node.name == "TerminalExecutionError"
	)
	function = next(
		node
		for node in tree.body
		if isinstance(node, ast.FunctionDef) and node.name == "validateCommand"
	)
	module = ast.Module(body=[errorClass, function], type_ignores=[])
	namespace = {"unicodedata": unicodedata}
	exec(compile(module, str(EXECUTION_PATH), "exec"), namespace)
	return namespace["validateCommand"], namespace["TerminalExecutionError"]


class AIProviderTests(unittest.TestCase):
	def test_context_redacts_common_secrets_and_preserves_ends(self):
		context = aiProviders.prepareTerminalContext(
			"start API_KEY=secret-value\n"
			+ ("middle\n" * 1000)
			+ "Authorization: Bearer abc123\nend",
			4000,
			redactSecrets=True,
		)

		self.assertTrue(context.truncated)
		self.assertEqual(context.redactionCount, 2)
		self.assertIn("start API_KEY=[REDACTED]", context.text)
		self.assertIn("Authorization: Bearer [REDACTED]", context.text)
		self.assertTrue(context.text.endswith("end"))
		self.assertNotIn("secret-value", context.text)
		self.assertNotIn("abc123", context.text)

	def test_structured_response_validates_commands(self):
		response = aiProviders._validateResponse(
			json.dumps(
				{
					"answer": "The service is not running.",
					"commands": [
						{
							"shell": "PowerShell",
							"command": "Get-Service Example",
							"explanation": "Checks the service.",
							"requiresAdministrator": False,
							"cautions": [],
						},
					],
				},
			),
		)

		self.assertEqual(response.answer, "The service is not running.")
		self.assertEqual(response.commands[0].command, "Get-Service Example")

	def test_ai_response_markdown_is_formatted_as_plain_text(self):
		self.assertEqual(
			aiProviders.formatAIText(
				"## Cause\n**Service failed** because `demo` stopped.\n"
				"> [Open docs](https://example.com)\n* Restart it",
			),
			"Cause\nService failed because demo stopped.\n"
			"Open docs (https://example.com)\n- Restart it",
		)

	def test_structured_response_rejects_multiline_commands(self):
		with self.assertRaises(aiProviders.AIProviderError):
			aiProviders._validateResponse(
				json.dumps(
					{
						"answer": "Try this.",
						"commands": [
							{
								"shell": "bash",
								"command": "echo safe\nrm -rf output",
								"explanation": "Invalid multiline suggestion.",
								"requiresAdministrator": False,
								"cautions": [],
							},
						],
					},
				),
			)

	def test_groq_uses_free_model_and_strict_schema(self):
		captured = {}

		def post(url, payload, headers):
			captured.update(url=url, payload=payload, headers=headers)
			return {
				"choices": [
					{
						"message": {
							"content": json.dumps({"answer": "Works.", "commands": []}),
						},
					},
				],
			}

		with patch.object(aiProviders, "_postJson", post):
			response = aiProviders.askAI(
				aiProviders.PROVIDER_GROQ,
				"key",
				aiProviders.DEFAULT_MODELS[aiProviders.PROVIDER_GROQ],
				"PowerShell",
				"PS> test",
				[],
				"Why?",
			)

		self.assertEqual(response.answer, "Works.")
		self.assertEqual(captured["payload"]["model"], "openai/gpt-oss-120b")
		self.assertTrue(
			captured["payload"]["response_format"]["json_schema"]["strict"],
		)
		self.assertIn("<TERMINAL_OUTPUT>", captured["payload"]["messages"][0]["content"])
		self.assertNotIn("key", json.dumps(captured["payload"]))

	def test_google_uses_helium_and_json_schema(self):
		captured = {}

		def post(url, payload, headers):
			captured.update(url=url, payload=payload, headers=headers)
			return {
				"candidates": [
					{
						"content": {
							"parts": [
								{"text": json.dumps({"answer": "Works.", "commands": []})},
							],
						},
					},
				],
			}

		with patch.object(aiProviders, "_postJson", post):
			response = aiProviders.askAI(
				aiProviders.PROVIDER_GOOGLE,
				"key",
				aiProviders.DEFAULT_MODELS[aiProviders.PROVIDER_GOOGLE],
				"Git Bash",
				"$ test",
				[],
				"Why?",
			)

		self.assertEqual(response.answer, "Works.")
		self.assertIn("gemini-helium", captured["url"])
		self.assertEqual(
			captured["payload"]["generationConfig"]["responseMimeType"],
			"application/json",
		)
		self.assertIn(
			"responseJsonSchema",
			captured["payload"]["generationConfig"],
		)
		self.assertEqual(captured["headers"], {"x-goog-api-key": "key"})

	def test_terminal_command_validation_rejects_control_characters(self):
		validateCommand, errorClass = loadValidateCommand()
		self.assertEqual(validateCommand("  echo ready  "), "echo ready")
		for command in (
			"",
			"echo first\necho second",
			"echo\0hidden",
			"echo\tvalue",
			"echo safe\u202erm -rf output",
		):
			with self.subTest(command=command):
				with self.assertRaises(errorClass):
					validateCommand(command)


class AIIntegrationStaticTests(unittest.TestCase):
	def test_viewer_button_opens_modeless_native_chat(self):
		pluginSource = PLUGIN_PATH.read_text(encoding="utf-8")
		chatSource = AI_CHAT_PATH.read_text(encoding="utf-8")
		self.assertIn("class AskAIButton:", pluginSource)
		self.assertIn('action == "ask-ai"', pluginSource)
		self.assertIn("showAIChat(", pluginSource)
		self.assertIn("cleanText(context[\"text\"])", chatSource)
		self.assertIn("dialog.Show()", chatSource)
		self.assertNotIn("ShowModal()\n\t\treturn dialog", chatSource)

	def test_chat_supports_enter_send_and_shift_enter_newline(self):
		source = AI_CHAT_PATH.read_text(encoding="utf-8")
		self.assertIn("event.GetKeyCode() == wx.WXK_RETURN", source)
		self.assertIn("not event.ShiftDown()", source)
		self.assertIn("event.Skip()", source)
		self.assertIn("wx.ListBox", source)

	def test_messages_open_with_enter_escape_and_copy_with_ctrl_c(self):
		source = AI_CHAT_PATH.read_text(encoding="utf-8")
		self.assertIn("def _dialogKeyDown(", source)
		self.assertIn("wx.Window.FindFocus() is not self.transcript", source)
		self.assertIn("def _viewMessage(", source)
		self.assertIn("event.ControlDown()", source)
		self.assertIn("event.GetKeyCode() == wx.WXK_ESCAPE", source)
		self.assertIn("self.text.SetInsertionPoint(0)", source)
		self.assertIn("self.text.SetSelection(0, 0)", source)
		self.assertIn("self.transcript.SetFocus()", source)
		self.assertIn("AccessibleTerminalViewer Assistant", source)
		self.assertNotIn("self.messageText", source)
		self.assertNotIn("self.copyButton", source)
		self.assertNotIn("viewContextButton", source)

	def test_api_keys_use_windows_credential_manager(self):
		source = CREDENTIALS_PATH.read_text(encoding="utf-8")
		settingsSource = AI_SETTINGS_PATH.read_text(encoding="utf-8")
		self.assertIn("CredWriteW", source)
		self.assertIn("CredReadW", source)
		self.assertIn("CredDeleteW", source)
		self.assertNotIn('"apiKey": "string', settingsSource)
		self.assertIn("wx.TE_PASSWORD", settingsSource)

	def test_settings_registration_imports_its_nvda_module(self):
		source = PLUGIN_PATH.read_text(encoding="utf-8")
		self.assertIn("from gui import settingsDialogs", source)
		self.assertIn(
			"settingsDialogs.NVDASettingsDialog.categoryClasses",
			source,
		)
		self.assertNotIn("gui.settingsDialogs", source)

	def test_command_execution_is_opt_in_reviewed_and_target_bound(self):
		pluginSource = PLUGIN_PATH.read_text(encoding="utf-8")
		chatSource = AI_CHAT_PATH.read_text(encoding="utf-8")
		executionSource = EXECUTION_PATH.read_text(encoding="utf-8")
		self.assertIn('"allowCommandExecution": "boolean(default=false)"', AI_SETTINGS_PATH.read_text(encoding="utf-8"))
		self.assertIn("CommandReviewDialog", chatSource)
		self.assertIn("Insert without executing", chatSource)
		self.assertIn('getAISettings()["allowCommandExecution"]', pluginSource)
		self.assertIn('context["rootWindowHandle"]', pluginSource)
		self.assertIn("winUser.isWindow(windowHandle)", executionSource)
		self.assertIn("winUser.getForegroundWindow() != windowHandle", executionSource)
		self.assertIn('fromName("enter").send()', executionSource)
		self.assertIn("unicodedata.category(character)", executionSource)

	def test_addon_shutdown_cancels_late_chat_callbacks(self):
		pluginSource = PLUGIN_PATH.read_text(encoding="utf-8")
		chatSource = AI_CHAT_PATH.read_text(encoding="utf-8")
		self.assertIn("def closeForShutdown(self):", chatSource)
		self.assertIn("self._requestNumber += 1", chatSource)
		self.assertIn("self._aiChatDialog.closeForShutdown()", pluginSource)


if __name__ == "__main__":
	unittest.main()
