// ScriptedModelRecords.h: two small value records of the scripted model draw, under the map's
// placeholder names (the ledger spells every method of these classes with them).
// Target facts: BfmeFixedObject60's copy constructor 0x000B41EF copies three words, builds the
// 48-byte matrix with the count-3 vector constructor (16-byte rows with a trivial constructor)
// and copies it row by row; its assignment 0x000B4384 copies the same fields.
// BfmeThingVKE's 0x000B6D4B (the map's bfmeInitVKE, a constructor in all but name: it returns this) copy-constructs
// a leading string, copies a byte and four words, and copies a 64-byte block with `rep movs`.
#pragma once
#ifndef BFME2_SCRIPTEDMODELRECORDS_H
#define BFME2_SCRIPTEDMODELRECORDS_H

#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "WWMath/Matrix3D.h"

struct BfmeFixedObject60
{
	BfmeFixedObject60(const BfmeFixedObject60 &src);
	BfmeFixedObject60 &operator=(const BfmeFixedObject60 &src);

	Real m_unk0x00;
	Real m_unk0x04;
	Real m_unk0x08;
	Matrix3D m_transform;		// +0x0C
};
typedef char BfmeFixedObject60Size[(sizeof(BfmeFixedObject60) == 0x3C) ? 1 : -1];

struct BfmeThingVKEBlock
{
	Int m_words[16];
};

struct BfmeThingVKE
{
	BfmeThingVKE(const BfmeThingVKE &other);

	AsciiString m_name;			// +0x00
	Bool m_unk0x04;
	Int m_unk0x08;
	Int m_unk0x0C;
	Int m_unk0x10;
	Int m_unk0x14;
	BfmeThingVKEBlock m_block;	// +0x18
};
typedef char BfmeThingVKESize[(sizeof(BfmeThingVKE) == 0x58) ? 1 : -1];

#endif
