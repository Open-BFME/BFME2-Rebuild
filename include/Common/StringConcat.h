// StringConcat.h: expression-template string concatenation helpers used by
// registry path and main window title builders.
#pragma once
#ifndef BFME2_STRINGCONCAT_H
#define BFME2_STRINGCONCAT_H

#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"

class Rva000B3F84Pair
{
public:
	Rva000B3F84Pair() {}
	Rva000B3F84Pair *init(const char *src);
	int write(char *dst);
	void copyBytes(void *dst, int offset, int count);
	int copyWchars(unsigned short *dst);
	Rva000B3F84Pair *initWide(const unsigned short *src);
	void convertToWide(unsigned short *dst, int offset, int count);
	int convertToWideBuffer(unsigned short *dst);
	operator UnicodeString();
	int length() const { return m_len; }

	union
	{
		const char *m_ptr;
		const unsigned short *m_wptr;
	};
	int m_len;
};

struct Rva0023426A
{
	short m_char;
	int rva002342C5(short *dst) const;
};

struct PairWithChar : Rva000B3F84Pair
{
	unsigned short m_extraChar;
};

struct WinMainTitlePair : Rva000B3F84Pair
{
	int write(char *dst);
	int convertTitlePair(unsigned short *dst);
	operator UnicodeString();
	int length() const { return firstLength() + m_secondPair.length(); }
	int firstLength() const { return Rva000B3F84Pair::length(); }

	Rva000B3F84Pair m_secondPair;
};

struct Rva00234361
{
	const char *m_leftPtr;
	int m_leftLen;
	unsigned short m_char;
	const unsigned short *m_rightPtr;
	int m_rightLen;
	int rva00234361() const;
};

struct Rva002343C3TitleSegment : PairWithChar
{
	int convertToWideBufferWithExtra(unsigned short *dst);
	int convertTitleSegments(unsigned short *dst);
	operator UnicodeString();
	int length() const { return extendedLength() + m_secondPair.length(); }
	int extendedLength() const { return Rva000B3F84Pair::length() + 1; }

	Rva000B3F84Pair m_secondPair;
};

struct AsciiStringRef
{
	int write(char *dst);
	const AsciiString *m_string;
};

struct AsciiStringRefWithChar : AsciiStringRef
{
	int write(char *dst);
	char m_char;
};

struct Rva0002C9C2 : AsciiStringRefWithChar
{
	operator AsciiString();
	AsciiStringRef m_unk0x08;
};

Rva0002C9C2 operator+(const AsciiStringRefWithChar &left, const AsciiString &right);

struct AsciiStringPlusText : AsciiStringRef
{
	int length() const;
	int write(char *dst)
	{
		int n = AsciiStringRef::write(dst);
		return n + m_right.write(dst + n);
	}
	operator AsciiString();
	Rva000B3F84Pair m_right;
};

class AsciiStringPlusTwoTexts
{
public:
	int length() const;
	int copyToBuffer(char *dst);
	operator AsciiString();
	AsciiStringPlusText m_head;
	Rva000B3F84Pair m_suffix;
};

struct AsciiStringPlusThreeTexts
{
	int total() const;
	int copyToBuffer(char *dst);
	AsciiStringPlusTwoTexts m_head;
	Rva000B3F84Pair m_tail;
};

AsciiStringPlusThreeTexts *AppendStringText(AsciiStringPlusThreeTexts *out,
	const AsciiStringPlusTwoTexts *left, const char *right);

struct AsciiStringCharPlusText : AsciiStringRefWithChar
{
	int length() const;
	int write(char *dst);
	operator AsciiString();
	Rva000B3F84Pair m_right;
};

struct Rva002226E5TextPlusString
{
	int length() const;
	Rva000B3F84Pair m_text;
	AsciiStringRef m_string;
};

struct Rva00513E03
{
	int length() const;
	Rva002226E5TextPlusString m_head;
	Rva000B3F84Pair m_text;
	AsciiStringRef m_string;
};

struct Rva005E366A
{
	int length() const;
	Rva002226E5TextPlusString m_head;
	Rva000B3F84Pair m_tail;
};

struct Rva005E3693
{
	int length() const;
	Rva00513E03 m_head;
	Rva000B3F84Pair m_tail;
};

struct Rva0059B3E9
{
	int rva0059B3E9(char *dst);
	Rva000B3F84Pair m_text;
	AsciiStringRef m_string;
	Rva000B3F84Pair m_suffix;
};

struct Rva005E36A0
{
	int rva005E36A0(char *dst);
	Rva0059B3E9 m_head;
	AsciiStringRef m_tail;
};

struct Rva005E36C5
{
	int copyToBuffer(char *dst);
	Rva005E36A0 m_head;
	Rva000B3F84Pair m_tail;
};

struct Rva005D2F96S24
{
	Rva000B3F84Pair m_text;
	AsciiStringRef m_string;
	Rva000B3F84Pair m_suffix;
	AsciiStringRef m_tail;
};

struct Rva005E35F4S32
{
	Rva005D2F96S24 m_head;
	Rva000B3F84Pair m_tail;
};

struct Rva0023527FScales
{
	float m_scales[6];
	void resetScales();
};

inline AsciiStringRefWithChar operator+(const AsciiString &left, char ch)
{
	AsciiStringRefWithChar out;
	out.m_string = &left;
	out.m_char = ch;
	return out;
}

PairWithChar operator+(const Rva000B3F84Pair &left, unsigned short ch);
WinMainTitlePair operator+(const Rva000B3F84Pair &left, const unsigned short *right);
AsciiStringPlusText operator+(const AsciiString &left, const char *right);
AsciiStringCharPlusText operator+(const AsciiStringRefWithChar &left, const char *right);
Rva002343C3TitleSegment operator+(const PairWithChar &left, const unsigned short *right);
Rva000B3F84Pair makeStringRef(const char *src);

#endif
