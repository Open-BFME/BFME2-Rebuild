// StringConcat.h: the pieces of a narrow string concatenation expression. Each
// node keeps its left side by value and appends one more text to it. Most nodes
// are known only by their retail entry points.
#pragma once

class AsciiString;

// The pieces of a string concatenation expression: each node keeps its left
// side by value and appends one more text to it.
class AsciiStringRef
{
public:
	int write(char *dest);

	const AsciiString *m_string;
};

class Rva000B3F84Pair
{
public:
	Rva000B3F84Pair *init(const char *text);
	int write(char *dest);

	const char *m_text;
	int m_length;
};

class Rva002226E5TextPlusString
{
public:
	int length() const;

	Rva000B3F84Pair m_text;
	AsciiStringRef m_string;
};

class Rva00513E03
{
public:
	int length() const;

	Rva002226E5TextPlusString m_head;
	Rva000B3F84Pair m_text;
	AsciiStringRef m_string;
};

class Rva005E366A
{
public:
	int length() const;

	Rva002226E5TextPlusString m_head;
	Rva000B3F84Pair m_tail;
};

class Rva005E3693
{
public:
	int length() const;

	Rva00513E03 m_head;
	Rva000B3F84Pair m_tail;
};

class Rva0059B3E9
{
public:
	int rva0059B3E9(char *dest);

	Rva000B3F84Pair m_text;
	AsciiStringRef m_string;
	Rva000B3F84Pair m_suffix;
};

class Rva005E36A0
{
public:
	int rva005E36A0(char *dest);

	Rva0059B3E9 m_head;
	AsciiStringRef m_tail;
};

class Rva005E36C5
{
public:
	int copyToBuffer(char *dest);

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
