# Copyright (C) 2026 Ibrahim Badawy
# This file is covered by the GNU General Public License, version 2 or later.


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
		lineWithoutBreak = line.rstrip("\r\n")
		lineFolded = lineWithoutBreak.casefold()
		matchOffset = lineFolded.find(keywordFolded)
		while matchOffset >= 0:
			if offset + matchOffset + len(keywordFolded) > overlap:
				results.append((current.count("\n", 0, offset), lineWithoutBreak))
				break
			matchOffset = lineFolded.find(keywordFolded, matchOffset + 1)
		offset += len(line)
	return results
