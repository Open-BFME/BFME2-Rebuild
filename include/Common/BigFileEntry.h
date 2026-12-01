// BigFileEntry.h: one directory record of a BIG archive, read in place from the archive header.
#pragma once
#ifndef BFME2_BIGFILEENTRY_H
#define BFME2_BIGFILEENTRY_H

#include "Common/GameType.h"

UnsignedInt BigEndianToHost(UnsignedInt value);

// Big-endian offset and size, then a NUL-terminated path.
struct BigFileEntry
{
	UnsignedInt m_offset;
	UnsignedInt m_size;
	char m_name[1];

	UnsignedInt getOffset() const;
	UnsignedInt getSize() const;
	char *getNextRecord();
};

#endif
