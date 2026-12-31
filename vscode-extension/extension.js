const crypto = require("crypto");
const fs = require("fs");
const http = require("http");
const os = require("os");
const path = require("path");
const vscode = require("vscode");

const PROTOCOL_VERSION = 1;
const MAX_REQUEST_BYTES = 4096;
const MAX_RESPONSE_BYTES = 16 * 1024 * 1024;
const REQUEST_TIMEOUT_MS = 8000;
const STATE_DIRECTORY = path.join(
	process.env.LOCALAPPDATA || path.join(os.homedir(), "AppData", "Local"),
	"AccessibleTerminalViewer",
);
const METADATA_PATH = path.join(
	STATE_DIRECTORY,
	`vscode-bridge-${process.pid}-${vscode.env.sessionId}.json`,
);

class CaptureError extends Error {
	constructor(code, copied = false, clipboardText = undefined) {
		super(code);
		this.code = code;
		this.copied = copied;
		this.clipboardText = clipboardText;
	}
}

function writeJson(response, status, payload) {
	const body = Buffer.from(JSON.stringify(payload), "utf8");
	if (body.length > MAX_RESPONSE_BYTES) {
		const clipboardText = payload.clipboardText ?? payload.text;
		const fallback = Buffer.from(
			JSON.stringify({
				version: PROTOCOL_VERSION,
				id: payload.id,
				ok: false,
				error: "snapshotTooLarge",
				copied: payload.copied === true,
				clipboardHash: typeof clipboardText === "string"
					? crypto.createHash("sha256").update(clipboardText, "utf8").digest("hex")
					: undefined,
			}),
			"utf8",
		);
		response.writeHead(413, {
			"Content-Type": "application/json",
			"Content-Length": fallback.length,
		});
		response.end(fallback);
		return;
	}
	response.writeHead(status, {
		"Content-Type": "application/json",
		"Content-Length": body.length,
	});
	response.end(body);
}

function tokensMatch(expected, supplied) {
	if (typeof supplied !== "string") {
		return false;
	}
	const expectedBuffer = Buffer.from(expected, "utf8");
	const suppliedBuffer = Buffer.from(supplied, "utf8");
	return (
		expectedBuffer.length === suppliedBuffer.length
		&& crypto.timingSafeEqual(expectedBuffer, suppliedBuffer)
	);
}

async function captureActiveTerminal() {
	if (!vscode.window.state.focused) {
		throw new CaptureError("windowNotFocused");
	}
	const terminal = vscode.window.activeTerminal;
	if (!terminal) {
		throw new CaptureError("noActiveTerminal");
	}
	terminal.show(false);
	await vscode.commands.executeCommand("workbench.action.terminal.selectAll");
	if (!vscode.window.state.focused || vscode.window.activeTerminal !== terminal) {
		throw new CaptureError("activeTerminalChanged");
	}
	let clipboardText;
	let copied = false;
	try {
		await vscode.commands.executeCommand(
			"workbench.action.terminal.copyAndClearSelection",
		);
		copied = true;
		clipboardText = await vscode.env.clipboard.readText();
	} catch {
		throw new CaptureError("copyFailed", copied);
	}
	if (!vscode.window.state.focused || vscode.window.activeTerminal !== terminal) {
		throw new CaptureError("activeTerminalChanged", true, clipboardText);
	}
	return {
		text: clipboardText,
		clipboardText,
		copied: true,
		terminalName: terminal.name,
	};
}

function createRequestHandler(token) {
	let captureQueue = Promise.resolve();
	return (request, response) => {
		const remoteAddress = request.socket.remoteAddress;
		if (
			remoteAddress !== "127.0.0.1"
			&& remoteAddress !== "::1"
			&& remoteAddress !== "::ffff:127.0.0.1"
		) {
			request.destroy();
			return;
		}
		request.setTimeout(REQUEST_TIMEOUT_MS, () => request.destroy());
		if (request.method !== "POST" || request.url !== "/snapshot") {
			writeJson(response, 404, {
				version: PROTOCOL_VERSION,
				id: null,
				ok: false,
				error: "notFound",
				copied: false,
			});
			return;
		}
		const authorization = request.headers.authorization || "";
		if (!tokensMatch(token, authorization.replace(/^Bearer\s+/i, ""))) {
			writeJson(response, 401, {
				version: PROTOCOL_VERSION,
				id: null,
				ok: false,
				error: "unauthorized",
				copied: false,
			});
			return;
		}
		const chunks = [];
		let size = 0;
		request.on("data", (chunk) => {
			size += chunk.length;
			if (size > MAX_REQUEST_BYTES) {
				request.destroy();
				return;
			}
			chunks.push(chunk);
		});
		request.on("end", () => {
			let payload;
			try {
				payload = JSON.parse(Buffer.concat(chunks).toString("utf8"));
			} catch {
				writeJson(response, 400, {
					version: PROTOCOL_VERSION,
					id: null,
					ok: false,
					error: "invalidRequest",
					copied: false,
				});
				return;
			}
			const requestId = typeof payload.id === "string" ? payload.id : null;
			if (
				payload.version !== PROTOCOL_VERSION
				|| payload.action !== "snapshot"
				|| requestId === null
			) {
				writeJson(response, 400, {
					version: PROTOCOL_VERSION,
					id: requestId,
					ok: false,
					error: "invalidRequest",
					copied: false,
				});
				return;
			}
			const operation = captureQueue.then(() => captureActiveTerminal());
			captureQueue = operation.catch(() => undefined);
			operation.then(
				(result) => writeJson(response, 200, {
					version: PROTOCOL_VERSION,
					id: requestId,
					ok: true,
					...result,
				}),
				(error) => {
					const captureError = error instanceof CaptureError
						? error
						: new CaptureError("captureFailed");
					writeJson(response, 409, {
						version: PROTOCOL_VERSION,
						id: requestId,
						ok: false,
						error: captureError.code,
						copied: captureError.copied,
						clipboardText: captureError.clipboardText,
					});
				},
			);
		});
	};
}

async function activate(context) {
	const token = crypto.randomBytes(32).toString("hex");
	const server = http.createServer(createRequestHandler(token));
	await new Promise((resolve, reject) => {
		server.once("error", reject);
		server.listen(0, "127.0.0.1", resolve);
	});
	const address = server.address();
	if (!address || typeof address === "string") {
		server.close();
		throw new Error("Unable to determine the AccessibleTerminalViewer bridge port");
	}
	fs.mkdirSync(STATE_DIRECTORY, { recursive: true, mode: 0o700 });
	const metadata = {
		version: PROTOCOL_VERSION,
		port: address.port,
		token,
		pid: process.pid,
	};
	const temporaryPath = `${METADATA_PATH}.${process.pid}.tmp`;
	fs.writeFileSync(temporaryPath, JSON.stringify(metadata), {
		encoding: "utf8",
		mode: 0o600,
	});
	fs.renameSync(temporaryPath, METADATA_PATH);
	context.subscriptions.push({
		dispose() {
			server.close();
			try {
				fs.unlinkSync(METADATA_PATH);
			} catch {
				// The metadata file may already have been removed.
			}
		},
	});
}

function deactivate() {}

module.exports = {
	activate,
	deactivate,
	_test: {
		CaptureError,
		captureActiveTerminal,
		tokensMatch,
	},
};
