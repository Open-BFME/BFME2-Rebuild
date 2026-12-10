#pragma once
#ifndef BFME2_GETTING_BUILT_BEHAVIOR_INTERFACE_H
#define BFME2_GETTING_BUILT_BEHAVIOR_INTERFACE_H

#include "Common/GameType.h"

class Object;

// The construction interface starts with its own getter, a resume request,
// and the per-frame construction time refresh used by gates.
class GettingBuiltBehaviorInterface
{
public:
	virtual GettingBuiltBehaviorInterface *getGettingBuiltBehaviorInterface() = 0;
	virtual void resumeBuildingConstruction(Bool resume) = 0;
	virtual void updateConstructionTime() = 0;
	virtual void vslot3(Object *builder) = 0;
	virtual void vslot4(Bool flag) = 0;
	virtual void vslot5() = 0;
	virtual UnsignedByte vslot6() const = 0;
	virtual Bool vslot7(Object *builder) = 0;
	virtual Bool vslot8() = 0;
	virtual Bool vslot9() = 0;
	virtual void setRebuildFromHole(Bool rebuilding) = 0;
};

#endif
