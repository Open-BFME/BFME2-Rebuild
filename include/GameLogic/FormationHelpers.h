// FormationHelpers.h: small records used by the formation assistant's placement code.
#pragma once
#ifndef BFME2_FORMATIONHELPERS_H
#define BFME2_FORMATIONHELPERS_H

#include "Common/GameType.h"

class Object;
class ObjectFilter;

class FormationAssistant
{
public:
	static void enableFormations();
	static void disableFormations();
};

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

struct FormationRangeEntry
{
	Real m_near;
	Real m_far;
};

struct FormationRangeCheck
{
	Int exceedsFar(const FormationRangeEntry *entry, Real value);
};

struct FormationTreeNode1
{
	char m_pad[4];
	FormationTreeNode1 *m_parent;
	FormationTreeNode1 *m_left;
	FormationTreeNode1 *m_right;
};

struct FormationTree1
{
	FormationTreeNode1 *m_header;
	Int m_size;

	void eraseSubtree(FormationTreeNode1 *node);
	void clear();
};

struct FormationTreeNode2
{
	char m_pad[4];
	FormationTreeNode2 *m_parent;
	FormationTreeNode2 *m_left;
	FormationTreeNode2 *m_right;
};

struct FormationTree2
{
	FormationTreeNode2 *m_header;
	Int m_size;

	void eraseSubtree(FormationTreeNode2 *node);
	void clear();
};

struct FormationTreeNode3
{
	char m_pad[4];
	FormationTreeNode3 *m_parent;
	FormationTreeNode3 *m_left;
	FormationTreeNode3 *m_right;
};

struct FormationTree3
{
	FormationTreeNode3 *m_header;
	Int m_size;

	void eraseSubtree(FormationTreeNode3 *node);
	void clear();
};

#endif
