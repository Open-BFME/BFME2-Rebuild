// VersionBlock.h: entries and key ordering of the version block that VersionBlockParser reads.
#pragma once
#ifndef BFME2_VERSIONBLOCK_H
#define BFME2_VERSIONBLOCK_H

struct VersionBlockEntry
{
	const char *key;
	const char *fields[5];
};

class VersionBlockKeyCompare
{
public:
	bool lessEntries(const VersionBlockEntry *a, const VersionBlockEntry *b) const;
	bool lessEntryKey(const VersionBlockEntry *entry, const char *key) const;
	bool lessKeyEntry(const char *key, const VersionBlockEntry *entry) const;
};

#endif
