// Rva005C3A37Elem.h: a shown/hidden Apt element that tracks a small list of
// bindings, plus the thin owner views that forward to it through their
// second word.
#pragma once
#ifndef BFME2_RVA005C3A37ELEM_H
#define BFME2_RVA005C3A37ELEM_H

#include "Common/GameType.h"

class Rva005C3ACD
{
public:
	void rva005C3ACD();
};

class Rva005C3EA5
{
public:
	void Show();
};

class Rva005C3A37Elem
{
public:
	~Rva005C3A37Elem();
	void rva005C3B3E();

	UnsignedByte m_unk0x00[0x1C];
	Int m_count;										// 0x1C
	UnsignedByte m_unk0x20[0x25];
	Bool m_dirty;										// 0x45
};

class Rva005C3998
{
public:
	Int rva005C3998() const;

	UnsignedByte m_unk0x00[0x10];
	Int *m_value;										// 0x10
};

class Rva005C399EOneSetter
{
public:
	void enable();

	UnsignedByte m_unk0x00[0x45];
	Bool m_enabled;										// 0x45
};

class Rva00005C39A3PtrChaseField
{
public:
	Int get() const;

	UnsignedByte m_unk0x00[4];
	Rva005C3A37Elem *m_elem;							// 0x04
};

class Rva005C39AA
{
public:
	void rva005C39AA();

	UnsignedByte m_unk0x00[4];
	Rva005C3A37Elem *m_elem;							// 0x04
};

class Rva005C3E79
{
public:
	void hide();

	UnsignedByte m_unk0x00[4];
	Rva005C3ACD *m_elem;								// 0x04
};

class Rva005C3EE0
{
public:
	void show();

	UnsignedByte m_unk0x00[4];
	Rva005C3EA5 *m_elem;								// 0x04
};

class Rva005C3EE8
{
public:
	void clear();

	Rva005C3A37Elem *m_elem;							// 0x00
};

#endif
