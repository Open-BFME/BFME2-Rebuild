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
	Bool m_enabled;

	void disable();
};

struct FormationEntryVector
{
	struct Entry
	{
		Real m_values[8];
	};

	Entry *m_begin;
	Entry *m_end;
	Entry *m_capacityEnd;

	Int capacity() const;
};

struct FormationBitTable
{
	UnsignedInt *m_bits;

	UnsignedInt readSlotBits(UnsignedInt slot) const;
};

struct FormationFilterSet
{
	char m_pad[0xc];
	ObjectFilter **m_filtersBegin;
	ObjectFilter **m_filtersEnd;

	bool acceptsAny(Object *obj);
};

struct FormationGridCell
{
	Real m_values[3];
};

struct FormationGridRow
{
	FormationGridCell *m_cells;
	char m_pad[0x14];
};

struct FormationGrid
{
	FormationGridRow *m_rows;

	FormationGridCell *getCell(Int row, Int column);
};

struct FormationObjectRef
{
	Int m_pad;
	ObjectID m_id;
};

struct FormationTemplateOrder
{
	bool operator()(const FormationObjectRef *first, const FormationObjectRef *second) const;
};

#endif
