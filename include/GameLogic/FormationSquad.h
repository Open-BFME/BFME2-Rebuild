// FormationSquad.h: the rank-and-file layout AIGroup::createFormation builds for a group.
// A squad sorts its units into rows by locomotor formation priority and places each
// row behind the previous one. SIZE 0x1BC; each row is SIZE 0x1C.
#pragma once
#ifndef BFME2_FORMATIONSQUAD_H
#define BFME2_FORMATIONSQUAD_H

#include "Common/GameType.h"

class Object;
class Coord2D;

enum
{
	MAX_FORMATION_ROW_UNITS = 6,
	MAX_FORMATION_ROWS = 10,
	MAX_FORMATION_UNITS = 36
};

// One rank of a formation: the units placed side by side.
class FormationRow
{
public:
	FormationRow()
	{
		m_count = 0;
		for (Int i = 0; i < MAX_FORMATION_ROW_UNITS; ++i)
			m_units[i] = 0;
	}

	Int getMaxDepth() const;
	Int getTotalWidth() const;
	void addUnit(Object *unit);
	void place(const Coord2D *origin, Int formationID);

	Int m_count;
	Object *m_units[MAX_FORMATION_ROW_UNITS];
};

// Extent of a built formation in world units.
struct FormationDimensions
{
	Real m_depth;
	Real m_width;
};

class FormationSquad
{
public:
	FormationSquad();
	void AddUnit(Object *unit);
	void SetSquadWidth(Int width);
	void buildRows();
	void getDimensions(FormationDimensions *dimensions);
	void place(const Coord2D *origin, Int formationID);

	Int m_rowCount;
	Int m_squadWidth;
	FormationRow m_rows[MAX_FORMATION_ROWS];
	Int m_unitCount;
	Object *m_units[MAX_FORMATION_UNITS];
	Int m_maxWidth;
	Bool m_built;
};

#endif
