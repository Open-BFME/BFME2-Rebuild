// VersionBlock.h: the entry type and key comparator of the build-block parser behind Version (entries are 0x18 bytes
// with the key string first).
#pragma once
#ifndef BFME2_VERSIONBLOCK_H
#define BFME2_VERSIONBLOCK_H

struct VersionBlockEntry
{
	~VersionBlockEntry();
	const char *key;
	const char *value;
	char reserved[16];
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
};

#endif
