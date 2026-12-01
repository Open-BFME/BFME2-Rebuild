// FormationHelpers.h: small records used by the formation assistant's placement code.
#pragma once
#ifndef BFME2_FORMATIONHELPERS_H
#define BFME2_FORMATIONHELPERS_H

#include "Common/GameType.h"

class Object;
class ObjectFilter;

struct FormationSlotState
{
	char m_pad[0x34];
	Bool m_enabled;	// 0x34

	void disable();
};

struct FormationEntryVector
{
	struct Entry
	{
		Real m_values[8];
	};
	// SIZE 0x20

	Entry *m_begin;			// 0x0
	Entry *m_end;			// 0x4
	Entry *m_capacityEnd;	// 0x8

	Int capacity() const;
};

struct FormationMember
{
	char m_pad[0x38];
	Real m_x;	// 0x38
	Real m_y;	// 0x3C
};

Real formationDistanceSquared(const Real *center, const FormationMember *member);

struct FormationBitTable
{
	UnsignedInt *m_bits;	// 0x0

	UnsignedInt readSlotBits(UnsignedInt slot) const;
};

struct FormationFilterSet
{
	char m_pad[0xc];
	ObjectFilter **m_filtersBegin;	// 0xC
	ObjectFilter **m_filtersEnd;	// 0x10

	bool acceptsAny(Object *obj);
};

struct FormationGridCell
{
	Real m_values[3];
};
// SIZE 0xC

struct FormationGridRow
{
	FormationGridCell *m_cells;	// 0x0
	char m_pad[0x14];
};
// SIZE 0x18

struct FormationGrid
{
	FormationGridRow *m_rows;	// 0x0

	FormationGridCell *getCell(Int row, Int column);
};

#endif
