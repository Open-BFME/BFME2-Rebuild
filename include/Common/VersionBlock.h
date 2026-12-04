// VersionBlock.h: the entry type and key comparator of the build-block parser behind Version (entries are two strings, key first).
#pragma once
#ifndef BFME2_VERSIONBLOCK_H
#define BFME2_VERSIONBLOCK_H

#include <string>
#include <vector>
#include <algorithm>

struct VersionBlockEntry
{
	_STL::string key;
	_STL::string value;
};

struct Rva00427C19Cursor
{
	VersionBlockEntry *entry;
};

void Rva00427D00(Rva00427C19Cursor &cursor, int count);

class VersionBlockKeyCompare
{
public:
	bool lessEntries(const VersionBlockEntry *a, const VersionBlockEntry *b) const;
	bool lessEntryKey(const VersionBlockEntry *entry, const char *key) const;
	bool lessKeyEntry(const char *key, const VersionBlockEntry *entry) const;

	bool operator()(const VersionBlockEntry &entry, const char *key) const { return lessEntryKey(&entry, key); }
	bool operator()(const char *key, const VersionBlockEntry &entry) const { return lessKeyEntry(key, &entry); }
};

class VersionBlockParser
{
public:
	VersionBlockParser(const char *block);

	const char *lookupVersionValue(const char *key, const char *defaultValue);

private:
	bool parse(const char *block);

	int m_blockLength;
	_STL::vector<VersionBlockEntry> m_entries;
};

#endif
