#pragma once
// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// PartitionFilterWithinAttackRange.h: accepts a candidate that lies within
// the stored source object's attack range.
// Virtual table slot by slot: the deleting destructor in slot 0 is inherited
// from PartitionFilter and frees the object when asked; allow in slot 1 is
// overridden below and delegates to the AI attack-range test for the stored
// source object and the candidate; getPlayerMask in slot 2 is inherited
// unchanged and returns -1, the mask that admits every player.
// Zero Hour's corresponding filter tests each weapon slot inline; the retail
// allow instead calls the AI attack-range test.
#include "GameLogic/PartitionFilter.h"
class PartitionFilterWithinAttackRange : public PartitionFilter
{
public:
	PartitionFilterWithinAttackRange(const Object *obj) : m_obj(obj) {}
	virtual bool allow(Object *);	// slot 1: overridden to test the candidate against the stored source object's attack range
	const Object *m_obj;
};
typedef char PartitionFilterWithinAttackRangeSize[(sizeof(PartitionFilterWithinAttackRange) == 0x0C) ? 1 : -1];
