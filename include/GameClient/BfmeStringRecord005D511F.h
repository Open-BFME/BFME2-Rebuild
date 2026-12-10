// BfmeStringRecord005D511F.h: text record (ledger-named) with two words and a second text.
#pragma once
#ifndef BFME2_BFMESTRINGRECORD005D511F_H
#define BFME2_BFMESTRINGRECORD005D511F_H

#include <stddef.h>
#include "Common/GameType.h"
#include "Common/UnicodeString.h"

struct BfmeStringRecord005D511F
{
	UnicodeString m_unk0x00;								// +0x00
	Int m_unk0x04;										// +0x04
	Int m_unk0x08;										// +0x08
	UnicodeString m_unk0x0C;								// +0x0C
	Int m_unk0x10;										// +0x10

	BfmeStringRecord005D511F(const BfmeStringRecord005D511F &other);	// 0x005D511F
	BfmeStringRecord005D511F(const UnicodeString &text, UnsignedInt first, UnsignedInt second, const UnicodeString &extra, UnsignedInt third);	// 0x005D516E
	~BfmeStringRecord005D511F();							// 0x005D51B9
};
// SIZE 0x14
typedef char BfmeStringRecord005D511F_size[(sizeof(BfmeStringRecord005D511F) == 0x14) ? 1 : -1];
typedef char BfmeStringRecord005D511F_off_m_unk0x0C[(offsetof(BfmeStringRecord005D511F, m_unk0x0C) == 0x0C) ? 1 : -1];

#endif
