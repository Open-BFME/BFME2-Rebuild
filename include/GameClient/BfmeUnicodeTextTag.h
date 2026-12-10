// BfmeUnicodeTextTag.h: a tagged run of help-box text, and the kind-id
// getter its content sources share.
// Target facts: the tag keeps its vptr at +0, the text at +4 and the tag value
// at +8; matches compares the text first and the tag value second.
#pragma once
#ifndef BFME2_BFMEUNICODETEXTTAG_H
#define BFME2_BFMEUNICODETEXTTAG_H

#include "Common/UnicodeString.h"

// Hands out a fresh identifier to each kind that asks for one.
extern int TheNextContentKindId;

class Rva00406B39
{
public:
	int rva00406B39();
};

// A tagged run of text: the text plus the tag value that classifies it.
class BfmeUnicodeTextTag
{
public:
	virtual ~BfmeUnicodeTextTag();

	bool matches(const BfmeUnicodeTextTag *other) const;

private:
	UnicodeString m_text;
	int m_tag;
};

#endif // BFME2_BFMEUNICODETEXTTAG_H
