# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

from html import escape
import re
import unicodedata


_ANSI_SEQUENCE = re.compile(
	r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07]*(?:\x07|\x1b\\))",
)
_CURSOR_SEQUENCE = re.compile(r"\x1b\[[0-9;?]*[ABCDGdHfJK]")
_PROMPT = re.compile(
	r"^(?:"
	r"PS\s+.+?>.*"
	r"|(?:[A-Za-z]:|\\\\)[^>]*>.*"
	r"|(?:\([^)]+\)\s*)?[\w.-]+@[\w.-]+:[^$#]*[$#].*"
	r")$",
	re.IGNORECASE,
)
_KALI_PROMPT_TOP = re.compile(r"^\s*┌──\([^)]+\)-\[[^\]]+\]\s*$")
_KALI_PROMPT_COMMAND = re.compile(r"^\s*└─[$#](?:\s.*)?$")
_GIT_BASH_PROMPT_TOP = re.compile(
	r"^\s*[^\s@]+@[^\s]+\s+(?:MINGW(?:32|64)|MSYS|UCRT64)\s+.+$",
	re.IGNORECASE,
)
_GIT_BASH_PROMPT_COMMAND = re.compile(r"^\s*[$#](?:\s.*)?$")
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)(.+)$")
_NUMBERED_LIST_ITEM = re.compile(r"^\s*\d+[.)]\s+(.+)$")
_SEPARATOR_CELL = re.compile(r"^\s*:?[=\-─—]{2,}:?\s*$")
_COLUMN_RUN = re.compile(r"[=\-─—]{2,}")
_BOX_BORDER = re.compile(r"^[\s┌┬┐├┼┤└┴┘╔╦╗╠╬╣╚╩╝═─━+\-=]+$")
_GRID_BORDER = re.compile(r"^\s*\+(?:[-=]+\+){2,}\s*$")
_BOXED_HEADING = re.compile(r"^\s*\|\s*([^|]+?)\s*\|\s*$")
_TOOL_SECTION_HEADING = re.compile(
	r"^(?:"
	r"Nmap scan report for .+"
	r"|Host script results:"
	r"|Database:\s*.+"
	r"|Table:\s*.+"
	r"|Available sessions"
	r")$",
	re.IGNORECASE,
)
_DOTTED_KEY_VALUE = re.compile(r"^\s*(.+?)\.{3,}:\s*(.*)$")
_NIKTO_KEY_VALUE = re.compile(r"^\s*\+\s+([^:]{1,40}):\s*(.+)$")
_BRACKETED_RECORD = re.compile(r"^\s*\[([^\]]+)\]\s*(.*)$")
_TSHARK_ROW = re.compile(
	r"^\s*(\d+)\s+(\d+(?:\.\d+)?)\s+(\S+)\s+(?:→|->)\s+"
	r"(\S+)\s+(\S+)\s+(\d+)\s+(.*)$",
)
_ARP_SCAN_ROW = re.compile(
	r"^\s*((?:\d{1,3}\.){3}\d{1,3})\s+"
	r"([0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5})\s+(.+)$",
)
_FFUF_ROW = re.compile(
	r"^\s*(.+?)\s+\[Status:\s*(\d+),\s*Size:\s*(\d+),\s*"
	r"Words:\s*(\d+),\s*Lines:\s*(\d+),\s*Duration:\s*([^\]]+)\]\s*$",
)
_GOBUSTER_ROW = re.compile(
	r"^\s*(\S.*?)\s+\(Status:\s*(\d+)\)"
	r"(?:\s+\[Size:\s*(\d+)\])?"
	r"(?:\s+\[-->\s*(.+?)\])?\s*$",
)
_BRAILLE_BLANK = "\u2800"

_KNOWN_TABLE_SCHEMAS = (
	(
		re.compile(r"^\s*BSSID\s+.*\bBeacons\b.*#Data.*\bESSID\b"),
		("BSSID", "PWR", "RXQ", "Beacons", "#Data,", "#/s", "CH", "MB", "ENC", "CIPHER", "AUTH", "WPS", "ESSID"),
		re.compile(r"^[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}\b"),
	),
	(
		re.compile(r"^\s*BSSID\s+STATION\s+.*\bFrames\b.*\bProbe"),
		("BSSID", "STATION", "PWR", "Rate", "Lost", "Frames", "Notes", "Probes", "Probe"),
		re.compile(r"^(?:[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}\b|\(not associated\))"),
	),
	(
		re.compile(r"^\s*#\s+BSSID\s+ESSID\s+Encryption\s*$"),
		("#", "BSSID", "ESSID", "Encryption"),
		re.compile(r"^\d+\b"),
	),
	(
		re.compile(r"^\s*PORT\s+STATE\s+SERVICE(?:\s+VERSION)?\s*$"),
		("PORT", "STATE", "SERVICE", "VERSION"),
		re.compile(r"^\d+/(?:tcp|udp|sctp)\b", re.IGNORECASE),
	),
	(
		re.compile(r"^\s*BSSID\s+Ch\s+dBm\s+WPS\s+Lck\s+Vendor\s+ESSID\s*$", re.IGNORECASE),
		("BSSID", "Ch", "dBm", "WPS", "Lck", "Vendor", "ESSID"),
		re.compile(r"^[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}\b"),
	),
	(
		re.compile(r"^\s*IP\s+At MAC Address\s+Count\s+Len\s+MAC Vendor / Hostname\s*$"),
		("IP", "At MAC Address", "Count", "Len", "MAC Vendor / Hostname"),
		re.compile(r"^(?:\d{1,3}\.){3}\d{1,3}\b"),
	),
	(
		re.compile(r"^\s*#\s+Name\s+Disclosure Date\s+Rank\s+Check\s+Description\s*$"),
		("#", "Name", "Disclosure Date", "Rank", "Check", "Description"),
		re.compile(r"^\d+\b"),
	),
	(
		re.compile(r"^\s*Name\s+Current Setting\s+Required\s+Description\s*$"),
		("Name", "Current Setting", "Required", "Description"),
		re.compile(r"^\S+\b"),
	),
	(
		re.compile(r"^\s*Id\s+Name\s+Type\s+Information\s+Connection\s*$"),
		("Id", "Name", "Type", "Information", "Connection"),
		re.compile(r"^\d+\b"),
	),
)

_PATTERN_TABLES = (
	(_TSHARK_ROW, ("No.", "Time", "Source", "Destination", "Protocol", "Length", "Info")),
	(_ARP_SCAN_ROW, ("IP address", "MAC address", "Vendor")),
	(_FFUF_ROW, ("Path", "Status", "Size", "Words", "Lines", "Duration")),
	(_GOBUSTER_ROW, ("Path", "Status", "Size", "Redirect")),
)


def _normalize(text):
	text = text.replace("\r\n", "\n").replace("\0", " ")
	if not _CURSOR_SEQUENCE.search(text):
		return _ANSI_SEQUENCE.sub("", text.replace("\r", "\n"))

	lines = [""]
	row = 0
	column = 0

	def ensureRow(target):
		while len(lines) <= target:
			lines.append("")

	def write(character):
		nonlocal column
		ensureRow(row)
		line = lines[row]
		if len(line) < column:
			line += " " * (column - len(line))
		if column < len(line):
			line = line[:column] + character + line[column + 1:]
		else:
			line += character
		lines[row] = line
		column += 1

	def applySequence(sequence):
		nonlocal lines, row, column
		if sequence.startswith("\x1b]"):
			return
		command = sequence[-1]
		rawParameters = sequence[2:-1].lstrip("?")
		parameters = [
			int(value) if value else 0
			for value in rawParameters.split(";")
		] if rawParameters else [0]
		if command in ("H", "f"):
			row = max(0, (parameters[0] or 1) - 1)
			column = max(0, (parameters[1] if len(parameters) > 1 else 1) - 1)
			ensureRow(row)
		elif command == "A":
			row = max(0, row - (parameters[0] or 1))
		elif command == "B":
			row += parameters[0] or 1
			ensureRow(row)
		elif command == "C":
			column += parameters[0] or 1
		elif command == "D":
			column = max(0, column - (parameters[0] or 1))
		elif command == "G":
			column = max(0, (parameters[0] or 1) - 1)
		elif command == "d":
			row = max(0, (parameters[0] or 1) - 1)
			ensureRow(row)
		elif command == "J":
			mode = parameters[0]
			if mode in (2, 3):
				lines = [""]
				row = 0
				column = 0
			elif mode == 0:
				ensureRow(row)
				lines[row] = lines[row][:column]
				del lines[row + 1:]
		elif command == "K":
			ensureRow(row)
			mode = parameters[0]
			if mode == 0:
				lines[row] = lines[row][:column]
			elif mode == 1:
				lines[row] = " " * min(column, len(lines[row])) + lines[row][column:]
			elif mode == 2:
				lines[row] = ""

	position = 0
	for match in _ANSI_SEQUENCE.finditer(text):
		for character in text[position:match.start()]:
			if character == "\n":
				row += 1
				column = 0
				ensureRow(row)
			elif character == "\r":
				column = 0
			elif character == "\b":
				column = max(0, column - 1)
			else:
				write(character)
		applySequence(match.group())
		position = match.end()
	for character in text[position:]:
		if character == "\n":
			row += 1
			column = 0
			ensureRow(row)
		elif character == "\r":
			column = 0
		elif character == "\b":
			column = max(0, column - 1)
		else:
			write(character)
	return "\n".join(lines)


def _normalizeLine(line):
	normalized = []
	for character in line.expandtabs(4):
		category = unicodedata.category(character)
		if character == _BRAILLE_BLANK or category.startswith("Z"):
			normalized.append(" ")
		elif category == "Cc":
			continue
		else:
			normalized.append(character)
	return "".join(normalized).rstrip()


def _hasVisibleContent(line):
	return any(
		character != _BRAILLE_BLANK
		and not character.isspace()
		and not unicodedata.category(character).startswith(("C", "Z"))
		for character in line
	)


def cleanLines(text):
	return [
		normalizedLine
		for line in _normalize(text).split("\n")
		if _hasVisibleContent(normalizedLine := _normalizeLine(line))
	]


def cleanText(text):
	return "\n".join(cleanLines(text))


def findSearchMatches(text, keyword):
	keyword = keyword.strip()
	if not keyword:
		return []
	needle = keyword.casefold()
	matches = []
	lineOccurrences = {}
	keywordOccurrence = 0
	for index, line in enumerate(cleanLines(text)):
		foldedLine = line.casefold()
		if needle not in foldedLine:
			continue
		lineOccurrence = lineOccurrences.get(foldedLine, 0)
		matches.append(
			{
				"line": line,
				"lineIndex": index,
				"lineNumber": index + 1,
				"lineOccurrence": lineOccurrence,
				"keywordOccurrence": keywordOccurrence,
			},
		)
		lineOccurrences[foldedLine] = lineOccurrence + 1
		keywordOccurrence += foldedLine.count(needle)
	return matches


def _isPrompt(line):
	return bool(
		_PROMPT.match(line.strip())
		or _KALI_PROMPT_COMMAND.match(line)
	)


def _splitPipeRow(line):
	normalized = re.sub(r"[│┃║]", "|", line).strip()
	if normalized.startswith("|"):
		normalized = normalized[1:]
	if normalized.endswith("|"):
		normalized = normalized[:-1]
	return [cell.strip() for cell in normalized.split("|")]


def _looksLikePipeRow(line):
	normalized = re.sub(r"[│┃║]", "|", line)
	return normalized.count("|") >= 2 and not _BOX_BORDER.match(normalized)


def _isSeparatorRow(cells):
	return bool(cells) and all(_SEPARATOR_CELL.match(cell) for cell in cells)


def _renderTable(rows, header=True):
	if not rows:
		return ""
	columnCount = max(len(row) for row in rows)
	normalizedRows = [row + [""] * (columnCount - len(row)) for row in rows]
	parts = ["<table>"]
	start = 0
	if header:
		parts.append("<thead><tr>")
		parts.extend(f"<th scope=\"col\">{escape(cell)}</th>" for cell in normalizedRows[0])
		parts.append("</tr></thead>")
		start = 1
	if start < len(normalizedRows):
		parts.append("<tbody>")
		for row in normalizedRows[start:]:
			parts.append("<tr>")
			parts.extend(f"<td>{escape(cell)}</td>" for cell in row)
			parts.append("</tr>")
		parts.append("</tbody>")
	parts.append("</table>")
	return "".join(parts)


def _parsePipeTable(lines, start):
	rows = []
	index = start
	while index < len(lines) and _looksLikePipeRow(lines[index]):
		rows.append(_splitPipeRow(lines[index]))
		index += 1
	if len(rows) < 2:
		return None

	width = len(rows[0])
	if width < 2 or any(len(row) != width for row in rows):
		return None
	if len(rows) > 1 and _isSeparatorRow(rows[1]):
		del rows[1]
	return _renderTable(rows), index


def _splitFixedWidthRow(line, runs):
	boundaries = [
		(left.end() + right.start()) // 2
		for left, right in zip(runs, runs[1:])
	]
	cells = []
	columnStart = 0
	for columnEnd in [*boundaries, None]:
		cells.append(line[columnStart:columnEnd].strip())
		columnStart = columnEnd
	return cells


def _parseFixedWidthTable(lines, start):
	if start + 1 >= len(lines):
		return None
	runs = list(_COLUMN_RUN.finditer(lines[start + 1]))
	if len(runs) < 2:
		return None

	rows = [_splitFixedWidthRow(lines[start], runs)]
	index = start + 2
	while index < len(lines):
		line = lines[index]
		if not line.strip() or _isPrompt(line):
			break
		if _COLUMN_RUN.fullmatch(line.strip()):
			index += 1
			continue
		row = _splitFixedWidthRow(line, runs)
		if sum(bool(cell) for cell in row) < 1:
			break
		rows.append(row)
		index += 1
	if len(rows) < 2:
		return None
	return _renderTable(rows), index


def _findSchema(line):
	return next(
		(
			(headerPattern, labels, rowPattern)
			for headerPattern, labels, rowPattern in _KNOWN_TABLE_SCHEMAS
			if headerPattern.match(line)
		),
		None,
	)


def _schemaColumns(line, labels):
	columns = []
	searchStart = 0
	for label in labels:
		position = line.find(label, searchStart)
		if position < 0:
			continue
		columns.append((position, label))
		searchStart = position + len(label)
	return columns


def _splitAtColumns(line, columns):
	return [
		line[columnStart:columnEnd].strip()
		for (columnStart, _label), (columnEnd, _nextLabel) in zip(
			columns,
			[*columns[1:], (None, None)],
		)
	]


def _parseKnownTable(lines, start):
	schema = _findSchema(lines[start])
	if not schema:
		return None
	_headerPattern, labels, rowPattern = schema
	columns = _schemaColumns(lines[start], labels)
	if len(columns) < 3:
		return None
	rows = [[label for _position, label in columns]]
	index = start + 1
	while index < len(lines):
		line = lines[index]
		if _findSchema(line) or _isPrompt(line) or not rowPattern.match(line.strip()):
			break
		row = _splitAtColumns(line, columns)
		if sum(bool(cell) for cell in row) < 2:
			break
		rows.append(row)
		index += 1
	if len(rows) < 2:
		return None
	return _renderTable(rows), index


def _parseGridTable(lines, start):
	if (
		not _GRID_BORDER.match(lines[start])
		or start + 2 >= len(lines)
		or not _looksLikePipeRow(lines[start + 1])
	):
		return None
	rows = []
	index = start + 1
	while index < len(lines):
		line = lines[index]
		if _GRID_BORDER.match(line):
			index += 1
			continue
		if not _looksLikePipeRow(line):
			break
		row = _splitPipeRow(line)
		if rows and len(row) != len(rows[0]):
			break
		rows.append(row)
		index += 1
	if len(rows) < 2:
		return None
	return _renderTable(rows), index


def _parsePatternTable(lines, start):
	for rowPattern, headers in _PATTERN_TABLES:
		firstMatch = rowPattern.match(lines[start])
		if not firstMatch:
			continue
		rows = [list(headers), [value or "" for value in firstMatch.groups()]]
		index = start + 1
		while index < len(lines):
			match = rowPattern.match(lines[index])
			if not match:
				break
			rows.append([value or "" for value in match.groups()])
			index += 1
		return _renderTable(rows), index
	return None


def _parseKeyValueTable(lines, start):
	for pattern in (_DOTTED_KEY_VALUE, _NIKTO_KEY_VALUE):
		firstMatch = pattern.match(lines[start])
		if not firstMatch:
			continue
		rows = [["Field", "Value"], list(firstMatch.groups())]
		index = start + 1
		while index < len(lines):
			match = pattern.match(lines[index])
			if not match:
				break
			rows.append(list(match.groups()))
			index += 1
		if len(rows) < 3:
			return None
		return _renderTable(rows), index
	return None


def _parseBracketedRecords(lines, start):
	firstMatch = _BRACKETED_RECORD.match(lines[start])
	if not firstMatch:
		return None
	rows = [["Status", "Message"], list(firstMatch.groups())]
	index = start + 1
	while index < len(lines):
		match = _BRACKETED_RECORD.match(lines[index])
		if not match:
			break
		rows.append(list(match.groups()))
		index += 1
	if len(rows) < 3:
		return None
	return _renderTable(rows), index


def _renderPreformatted(lines):
	return f"<pre>{escape(chr(10).join(lines))}</pre>"


def _resultTargetAttributes(index):
	return f'id="detectedResult{index}" tabindex="0"'


def _markResultOccurrences(text, results, keyword):
	lines = cleanLines(text)
	searchEnd = len(lines)
	replacements = {}
	anchoredResults = []
	usedMarkers = set()
	for index in range(len(results) - 1, -1, -1):
		resultLine = _normalizeLine(results[index]["line"])
		lineIndex = next(
			(
				candidate
				for candidate in range(searchEnd - 1, -1, -1)
				if lines[candidate].casefold() == resultLine.casefold()
			),
			None,
		)
		if lineIndex is None:
			continue
		match = re.search(re.escape(keyword), lines[lineIndex], re.IGNORECASE)
		if not match:
			continue
		marker = next(
			(
				chr(codePoint)
				for codePoint in range(0xE000, 0xF8FF + 1)
				if chr(codePoint) not in text and chr(codePoint) not in usedMarkers
			),
			None,
		)
		if marker is None:
			raise RuntimeError("Too many detected results to mark")
		usedMarkers.add(marker)
		markerText = marker * (match.end() - match.start())
		matchedText = lines[lineIndex][match.start():match.end()]
		lines[lineIndex] = (
			lines[lineIndex][:match.start()]
			+ markerText
			+ lines[lineIndex][match.end():]
		)
		replacements[markerText] = (
			f"<span {_resultTargetAttributes(index)}>"
			f"<mark>{escape(matchedText)}</mark></span>"
		)
		anchoredResults.append(index)
		searchEnd = lineIndex
	return "\n".join(lines), replacements, list(reversed(anchoredResults))


def buildDocument(text, title, detectedLine=None):
	lines = cleanLines(text)
	parts = [
		"<!DOCTYPE html><html><head><meta charset=\"utf-8\">",
		"<style>h1,h2,h3,pre,table,ul,ol{margin-top:0;margin-bottom:0}</style>",
		"<title>",
		escape(title),
		"</title></head><body><main>",
	]
	if detectedLine:
		parts.extend(
			[
				'<h1 id="detectedResult" tabindex="0" autofocus>',
				escape(detectedLine),
				"</h1>",
				f"<h2>{escape(title)}</h2>",
			],
		)
	else:
		parts.append(f"<h1>{escape(title)}</h1>")
	parts.append(
		'<button type="button" data-atv-action="ask-ai">'
		"Ask AI about this output</button>",
	)
	index = 0
	plainLines = []

	def flushPlainLines():
		if plainLines:
			parts.append(_renderPreformatted(plainLines))
			plainLines.clear()

	while index < len(lines):
		line = lines[index]
		if (
			_KALI_PROMPT_TOP.match(line)
			and index + 1 < len(lines)
			and _KALI_PROMPT_COMMAND.match(lines[index + 1])
		):
			flushPlainLines()
			parts.append(
				f"<h2>{escape(line.strip())}<br>"
				f"{escape(lines[index + 1].strip())}</h2>",
			)
			index += 2
			continue
		if (
			_GIT_BASH_PROMPT_TOP.match(line)
			and index + 1 < len(lines)
			and _GIT_BASH_PROMPT_COMMAND.match(lines[index + 1])
		):
			flushPlainLines()
			parts.append(
				f"<h2>{escape(line.strip())}<br>"
				f"{escape(lines[index + 1].strip())}</h2>",
			)
			index += 2
			continue
		if _isPrompt(line):
			flushPlainLines()
			parts.append(f"<h2>{escape(line.strip())}</h2>")
			index += 1
			continue

		if (
			_BOX_BORDER.match(line)
			and index + 2 < len(lines)
			and (headingMatch := _BOXED_HEADING.match(lines[index + 1]))
			and _BOX_BORDER.match(lines[index + 2])
		):
			flushPlainLines()
			parts.append(f"<h3>{escape(headingMatch.group(1).strip())}</h3>")
			index += 3
			continue

		if _TOOL_SECTION_HEADING.match(line):
			flushPlainLines()
			parts.append(f"<h3>{escape(line.strip())}</h3>")
			index += 1
			continue

		gridTable = _parseGridTable(lines, index)
		if gridTable:
			flushPlainLines()
			table, index = gridTable
			parts.append(table)
			continue

		pipeTable = _parsePipeTable(lines, index)
		if pipeTable:
			flushPlainLines()
			table, index = pipeTable
			parts.append(table)
			continue

		knownTable = _parseKnownTable(lines, index)
		if knownTable:
			flushPlainLines()
			table, index = knownTable
			parts.append(table)
			continue

		fixedTable = _parseFixedWidthTable(lines, index)
		if fixedTable:
			flushPlainLines()
			table, index = fixedTable
			parts.append(table)
			continue

		patternTable = _parsePatternTable(lines, index)
		if patternTable:
			flushPlainLines()
			table, index = patternTable
			parts.append(table)
			continue

		keyValueTable = _parseKeyValueTable(lines, index)
		if keyValueTable:
			flushPlainLines()
			table, index = keyValueTable
			parts.append(table)
			continue

		bracketedRecords = _parseBracketedRecords(lines, index)
		if bracketedRecords:
			flushPlainLines()
			table, index = bracketedRecords
			parts.append(table)
			continue

		listMatch = _LIST_ITEM.match(line)
		if listMatch:
			flushPlainLines()
			ordered = bool(_NUMBERED_LIST_ITEM.match(line))
			tag = "ol" if ordered else "ul"
			items = []
			while index < len(lines):
				match = (_NUMBERED_LIST_ITEM if ordered else _LIST_ITEM).match(lines[index])
				if not match:
					break
				if not ordered and _NUMBERED_LIST_ITEM.match(lines[index]):
					break
				items.append(match.group(1))
				index += 1
			parts.append(f"<{tag}>")
			parts.extend(f"<li>{escape(item)}</li>" for item in items)
			parts.append(f"</{tag}>")
			continue

		plainLines.append(line)
		index += 1

	flushPlainLines()
	parts.append("</main></body></html>")
	return "".join(parts)


def buildResultsDocument(
	text,
	title,
	results,
	keyword,
	autoFocus=False,
):
	markedText, replacements, anchoredResults = _markResultOccurrences(
		text,
		results,
		keyword,
	)
	document = buildDocument(markedText, title)
	mainStart = document.index("<main>") + len("<main>")
	mainEnd = document.rindex("</main>")
	structuredBody = document[mainStart:mainEnd]
	for marker, replacement in replacements.items():
		structuredBody = structuredBody.replace(marker, replacement, 1)
	resultLinks = "".join(
		(
			'<li><span role="link" tabindex="0" '
			f'data-atv-result-target="detectedResult{index}" '
			f'aria-controls="detectedResult{index}" '
			'onclick="event.preventDefault();event.stopPropagation();return false;">'
			f"{escape(results[index].get('label', keyword))}"
			"</span></li>"
		)
		for index in anchoredResults
	)
	autoFocusScript = ""
	targetResultIndex = anchoredResults[0] if autoFocus and anchoredResults else None
	if targetResultIndex is not None:
		firstResultId = f"detectedResult{targetResultIndex}"
		autoFocusScript = (
			"<script>"
			"window.addEventListener('load',function(){"
			f"var target=document.getElementById('{firstResultId}');"
			"if(target){target.focus();}"
			"});"
			"</script>"
		)
	return (
		"<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
		"<style>"
		"body{margin:0}"
		".resultsLayout{display:grid;grid-template-columns:minmax(16rem,1fr) minmax(0,2fr);gap:1rem}"
		".resultsList{padding:1rem;border-right:1px solid}"
		".terminalContent{padding:1rem}"
		"h1,h2,h3,pre,table,ul,ol{margin-top:0;margin-bottom:0}"
		"mark{font-weight:bold}"
		"</style>"
		f"<title>{escape(title)}</title>"
		f"{autoFocusScript}"
		"</head><body>"
		'<div class="resultsLayout">'
		'<nav class="resultsList">'
		"<h1>Detected results</h1>"
		f"<ol>{resultLinks}</ol>"
		"</nav>"
		'<main class="terminalContent" aria-label="Structured terminal content">'
		f"{structuredBody}"
		"</main>"
		"</div></body></html>"
	)
