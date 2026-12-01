#pragma once

struct Rva0030D37BShrNAndField
{
	int get() const;
	char m_reserved[0x44];
	unsigned int m_bits;
};

struct Rva0030D385ShrNAndField
{
	int get() const;
	char m_reserved[0x44];
	unsigned int m_bits;
};

struct Rva0030D38FFields
{
	void setBit1();
	char m_reserved[0x44];
	unsigned int m_bits;
};

struct Rva0030D394Fields
{
	void setBit5();
	char m_reserved[0x44];
	unsigned int m_bits;
};

struct Rva0030D399Fields
{
	void setBit3();
	char m_reserved[0x44];
	unsigned int m_bits;
};

struct Rva0030D39EWords
{
	Rva0030D39EWords *initialize(unsigned long value);
	unsigned long m_first;
	unsigned long m_second;
};
