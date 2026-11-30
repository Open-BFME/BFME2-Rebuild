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
	virtual UnsignedByte vslot11() const = 0;
	virtual Real vslot12(Object *obj) = 0;
	virtual double vslot13() const = 0;
	virtual UnsignedByte vslot14() const = 0;
	virtual UnsignedByte vslot15() const = 0;
	virtual UnsignedByte vslot16() const = 0;
	virtual void vslot17(Int value) = 0;
	virtual void vslot18(Object *obj) = 0;
	virtual Bool vslot19() = 0;
	virtual Real vslot20(Object *obj) = 0;
	virtual void vslot21(Int value) = 0;
	virtual Bool vslot22(Object *obj) = 0;
	virtual Bool vslot23(Int value) = 0;
	virtual void vslot24() = 0;
	virtual Bool vslot25() = 0;
	virtual void vslot26() = 0;
};

#endif
