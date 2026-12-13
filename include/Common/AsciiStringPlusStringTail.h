#pragma once

#include "Common/Recorder.h"
#include "Common/StringConcat.h"

// The registry path builders append one more piece to a two-string concatenation: a single
// character or a text fragment.
struct AsciiStringPlusStringChar : public AsciiStringPlusString
{
public:
	int write(char *dst);

	char m_char;
};

class AsciiStringPlusStringText : public AsciiStringPlusString
{
public:
	operator AsciiString();
	int write(char *dst);

	Rva000B3F84Pair m_text;
};

// Wide string concatenation keeps references to both strings and inserts one character.
struct UnicodeStringRefWithChar : public BFME2WideStringRef
{
	unsigned short m_char;
};

class UnicodeStringCharPlusString
{
public:
	int length();

	UnicodeStringRefWithChar m_first;
	BFME2WideStringRef m_second;
};
