const assert = require("node:assert/strict");
const Module = require("node:module");
const test = require("node:test");

const commands = [];
const terminal = {
	name: "PowerShell",
	show(preserveFocus) {
		assert.equal(preserveFocus, false);
	},
};
const vscodeMock = {
	commands: {
		async executeCommand(command) {
			commands.push(command);
		},
	},
	env: {
		clipboard: {
			async readText() {
				return "PS C:\\> python test.py\nEnter your name: Ibrahim";
			},
		},
		sessionId: "test-session",
	},
	window: {
		activeTerminal: terminal,
		state: {
			focused: true,
		},
	},
};

const originalLoad = Module._load;
Module._load = function(request, parent, isMain) {
	if (request === "vscode") {
		return vscodeMock;
	}
	return originalLoad.call(this, request, parent, isMain);
};
const extension = require("./extension");
Module._load = originalLoad;

test("captures the focused terminal with VS Code terminal commands", async () => {
	commands.length = 0;

	const result = await extension._test.captureActiveTerminal();

	assert.deepEqual(commands, [
		"workbench.action.terminal.selectAll",
		"workbench.action.terminal.copyAndClearSelection",
	]);
	assert.equal(result.text, "PS C:\\> python test.py\nEnter your name: Ibrahim");
	assert.equal(result.copied, true);
	assert.equal(result.terminalName, "PowerShell");
});

test("rejects requests handled by a background VS Code window", async () => {
	vscodeMock.window.state.focused = false;
	try {
		await assert.rejects(
			extension._test.captureActiveTerminal(),
			(error) => error.code === "windowNotFocused",
		);
	} finally {
		vscodeMock.window.state.focused = true;
	}
});

test("reports that the clipboard changed when reading it fails", async () => {
	vscodeMock.env.clipboard.readText = async () => {
		throw new Error("clipboard unavailable");
	};
	try {
		await assert.rejects(
			extension._test.captureActiveTerminal(),
			(error) => error.code === "copyFailed" && error.copied === true,
		);
	} finally {
		vscodeMock.env.clipboard.readText = async () => (
			"PS C:\\> python test.py\nEnter your name: Ibrahim"
		);
	}
});

test("compares authentication tokens in constant time", () => {
	assert.equal(extension._test.tokensMatch("a".repeat(64), "a".repeat(64)), true);
	assert.equal(extension._test.tokensMatch("a".repeat(64), "b".repeat(64)), false);
	assert.equal(extension._test.tokensMatch("a".repeat(64), "short"), false);
});
