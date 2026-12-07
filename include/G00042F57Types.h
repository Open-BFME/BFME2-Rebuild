#pragma once

struct Rva00042F57ByteOneSetter
{
	char reserved[0x145];
	char flag;
	void enable();
};

struct Rva00042F5FByteOneSetter
{
	char reserved[0x146];
	char flag;
	void enable();
};

struct Rva00042F91FloatField
{
	char reserved[0x37E8];
	float value;
	float get() const;
};

struct Rva00042F98DwordField
{
	char reserved[0x3878];
	int value;
	int get() const;
};

struct Rva00042F9FDwordField
{
	char reserved[0x387C];
	int value;
	int get() const;
};

struct Rva00042FA6DwordField
{
	char reserved[0x37C0];
	int value;
	int get() const;
};

struct Rva00042FADDwordSlot
{
	char reserved[0x7EC];
	int value;
	void set(int newValue);
};

struct Rva00042FBABByteSlot
{
	char reserved[0x12C];
	unsigned char value;
	void set(unsigned char newValue);
};

struct GapTriple
{
	int first;
	int second;
	int third;
};

struct Rva00042FC7
{
	char reserved[0x144];
	GapTriple triple;
	void rva00042FC7(const GapTriple &source);
};
