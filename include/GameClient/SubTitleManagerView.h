// SubTitleManagerView.h: the list of subtitle entries the display reads (W3DDisplay's slot 28 takes one).
// Target facts: the entry pointer array is a vector at +0x14 (begin), +0x18 (end), +0x1C (capacity); each
// accessor tests its index against the element count, reports an out-of-range index and returns a default.
#pragma once
#ifndef BFME2_SUBTITLEMANAGERVIEW_H
#define BFME2_SUBTITLEMANAGERVIEW_H

#include "Common/GameType.h"

class SubtitleEntry;

// The pointer array of subtitle entries, laid out like the vector it is.
class SubtitleEntryList
{
public:
	Int size() const { return m_entriesEnd - m_entries; }
	SubtitleEntry *&operator[](Int index) { return m_entries[index]; }

private:
	SubtitleEntry **m_entries;							// +0
	SubtitleEntry **m_entriesEnd;						// +4
	SubtitleEntry **m_entriesCap;						// +8
};

class SubTitleManager
{
public:
	Bool HasBeenDisplayed(Int index);					// 0x000468AD
	void SetDisplayedStats(Int index);					// 0x00046973
	UnsignedInt GetColor(Int index);					// 0x000469CB
	void rva00046A27();

private:
	UnsignedByte m_unk0x00[0x14];
	SubtitleEntryList m_list;							// +0x14
};

#endif
