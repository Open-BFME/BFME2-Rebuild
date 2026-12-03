// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// The record a drawable-region iteration passes to the callback that keeps only
// the drawables of the best selection priority (Zero Hour's PickDrawableStruct is
// its model). The offsets are the ones the callback reads: the list at +0, a flag
// byte at +5, the two kind masks at +8 and +0x24, and the best priority at +0x40.
#pragma once
#ifndef BFME2_PRIORITYPICKDRAWABLE_H
#define BFME2_PRIORITYPICKDRAWABLE_H

#include "Common/GameType.h"
#include "Common/BitFlags.h"
#include "Common/StlList.h"

class Drawable;

// The callback calls this list's push_back and clear out of line; retail keeps
// both bodies with its own node pool, so this unit must not instantiate them.
namespace _STL {
template <> void list<Drawable *>::push_back(Drawable *const &__x);
template <> void _List_base<Drawable *, allocator<Drawable *> >::clear();
}

struct PriorityPickDrawableStruct
{
	_STL::list<Drawable *> *drawableListToFill;
	Bool m_unk0x04;
	Bool skipBuildingDozers;
	KindOfMaskType kindsToMatch;
	KindOfMaskType kindsToExclude;
	Int highestPriority;
};

enum PriorityPickResult
{
	PRIORITYPICK_ADDED,
	PRIORITYPICK_ADDED_AFTER_CLEARING,
	PRIORITYPICK_REJECTED
};

Int addDrawableToPriorityList(Drawable *draw, PriorityPickDrawableStruct *pick);

#endif
