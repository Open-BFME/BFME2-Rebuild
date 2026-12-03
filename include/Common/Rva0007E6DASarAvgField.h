// Rva0007E6DASarAvgField.h: owner of a counted pointer range.
// Target facts: the accessor subtracts the range's first pointer from its end
// pointer and shifts by three, so the elements are eight bytes wide. The owning
// type and the element type are unknown; Coord2D stands for the element width.
#pragma once
#ifndef BFME2_RVA0007E6DASARAVGFIELD_H
#define BFME2_RVA0007E6DASARAVGFIELD_H

#include "Common/Coord2D.h"

class Rva0007E6DASarAvgField
{
public:
	int get() const;

private:
	char m_unknown00[0x08];
	const Coord2D *m_begin;
	const Coord2D *m_end;
};

#endif
