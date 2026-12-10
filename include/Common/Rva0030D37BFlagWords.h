// Rva0030D37BFlagWords.h: the placeholder-named flag-word accessors the map lists at the start of the 0x0030D1xx gap unit.
// Every class is only the spelling of its ledger symbol; callers pass the real owner (flags word at +0x44) as `this`.
#pragma once
#ifndef BFME2_RVA0030D37BFLAGWORDS_H
#define BFME2_RVA0030D37BFLAGWORDS_H

#include "Common/GameType.h"

class Rva0030D37BShrNAndField
{
public:
	Int get() const;

private:
	Char m_pad[0x44];
	UnsignedInt m_bits;
};

class Rva0030D385ShrNAndField
{
public:
	Int get() const;

private:
	Char m_pad[0x44];
	UnsignedInt m_bits;
};

class Rva0030D38FFields
{
public:
	void setBit1();

private:
	Char m_pad[0x44];
	UnsignedInt m_bits;
};

class Rva0030D394Fields
{
public:
	void setBit5();

private:
	Char m_pad[0x44];
	UnsignedInt m_bits;
};

class Rva0030D399Fields
{
public:
	void setBit3();

private:
	Char m_pad[0x44];
	UnsignedInt m_bits;
};

struct Rva0030D39EWords
{
public:
	Rva0030D39EWords *initialize(unsigned long value);

private:
	UnsignedInt m_first;
	UnsignedInt m_second;
};

#endif
