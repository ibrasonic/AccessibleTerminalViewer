# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.

from difflib import SequenceMatcher
import re


_ANSI_SEQUENCE = re.compile(
	r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07]*(?:\x07|\x1b\\))",
)


def _suffixPrefixOverlap(previous, current):
	if not previous or not current:
		return 0
	if current.startswith(previous):
		return len(previous)

	prefixTable = [0] * len(current)
	matched = 0
	for index in range(1, len(current)):
		while matched and current[index] != current[matched]:
			matched = prefixTable[matched - 1]
		if current[index] == current[matched]:
			matched += 1
		prefixTable[index] = matched

	matched = 0
	for index, character in enumerate(previous):
		while matched and character != current[matched]:
			matched = prefixTable[matched - 1]
		if character == current[matched]:
			matched += 1
			if matched == len(current):
				if index == len(previous) - 1:
					return matched
				matched = prefixTable[matched - 1]
	return matched


def findNewMatchingLines(previous, current, keyword):
	keyword = keyword.strip()
	if not keyword or current == previous:
		return []

	overlap = _suffixPrefixOverlap(previous, current)
	searchStart = current.rfind("\n", 0, overlap) + 1
	keywordFolded = keyword.casefold()
	results = []
	offset = searchStart
	for line in current[searchStart:].splitlines(keepends=True):
		lineWithoutBreak = line.rstrip()
		lineFolded = lineWithoutBreak.casefold()
		matchOffset = lineFolded.find(keywordFolded)
		while matchOffset >= 0:
			if offset + matchOffset + len(keywordFolded) > overlap:
				results.append((current.count("\n", 0, offset), lineWithoutBreak))
				break
			matchOffset = lineFolded.find(keywordFolded, matchOffset + 1)
		offset += len(line)
	return results


def findChangedMatchingLines(previous, current, keyword):
	keyword = keyword.strip()
	if not keyword or current == previous:
		return []

	previousLines = previous.splitlines()
	currentLines = current.splitlines()
	keywordFolded = keyword.casefold()
	results = []
	matcher = SequenceMatcher(
		None,
		previousLines,
		currentLines,
		autojunk=False,
	)
	for operation, _previousStart, _previousEnd, currentStart, currentEnd in matcher.get_opcodes():
		if operation == "equal":
			continue
		for lineIndex in range(currentStart, currentEnd):
			line = currentLines[lineIndex].rstrip()
			if keywordFolded in line.casefold():
				results.append((lineIndex, line))
	return results


def findStreamMatchingLines(pendingLine, output, keyword):
	keyword = keyword.strip()
	combined = pendingLine + output
	lines = combined.split("\n")
	pendingLine = lines.pop()
	if not keyword:
		return [], pendingLine
	keywordFolded = keyword.casefold()
	results = []
	for line in lines:
		line = _ANSI_SEQUENCE.sub("", line).rstrip("\r")
		if keywordFolded in line.casefold():
			results.append(line)
	return results, pendingLine
