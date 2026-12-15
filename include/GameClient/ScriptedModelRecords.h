// ScriptedModelRecords.h: a small value record of the scripted model draw, under the map's
// placeholder name (the ledger spells every method of this class with it).
// Target facts: BfmeFixedObject60's copy constructor 0x000B41EF copies three words, builds the
// 48-byte matrix with the count-3 vector constructor (16-byte rows with a trivial constructor)
// and copies it row by row; its assignment 0x000B4384 copies the same fields.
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

#endif
