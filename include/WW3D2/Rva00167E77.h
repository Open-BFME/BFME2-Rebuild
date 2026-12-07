// Rva00167E77.h: field accessors of the gap unit that sits beside
// RingRenderObjClass. The owning classes are not recovered, so the ledger's
// placeholder spellings are kept.
#pragma once
#ifndef BFME2_RVA00167E77_H
#define BFME2_RVA00167E77_H

struct GapWords3
{
	int a;
	int b;
	int c;
};

struct GapHandle
{
	int value;
};

struct GapFloat3
{
	float x;
	float y;
	float z;
};

struct Rva00167E04
{
	char pad[12];
	GapWords3 words;
	void rva00167E04(const GapWords3 &value);
};

struct Rva00167E1C
{
	char pad[32];
	bool flag;
	void set(int value);
};

struct Rva00167E77
{
	char pad[232];
	GapHandle handle;
	char pad2[24];
	bool flag;
	GapHandle rva00167E77() const;
	void rva00167F26(int value);
};

struct Rva00167E86
{
	char pad[240];
	GapFloat3 vec;
	void rva00167E86(GapFloat3 &out) const;
};

struct Rva00167EA3FloatField
{
	char pad[252];
	float value;
	float get() const;
};

struct Rva00167EAAMovzxByteField
{
	char pad[260];
	unsigned char value;
	unsigned int get() const;
};

struct Rva00167EB2FloatField
{
	char pad[256];
	float value;
	float get() const;
};

struct Rva00167ED1FloatField
{
	char pad[236];
	float value;
	float get() const;
};

struct Rva00167ED8
{
	char pad[18];
	unsigned char flags;
	char pad2[217];
	float value;
	void rva00167ED8(float v);
};

struct Rva00167F15FloatField
{
	char pad[252];
	float value;
	void set(float value);
};

struct Rva00167F37FloatField
{
	char pad[256];
	float value;
	void set(float value);
};

#endif
