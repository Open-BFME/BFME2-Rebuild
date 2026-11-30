// GettingBuiltBehaviorInterface.h: pure virtual interface exposed by GettingBuiltBehavior.
// BehaviorModuleInterface slot 32 returns this subobject; slot 9 checks whether workerName is empty.
#pragma once
#ifndef BFME2_GETTINGBUILTBEHAVIORINTERFACE_H
#define BFME2_GETTINGBUILTBEHAVIORINTERFACE_H

#include "Common/GameType.h"

class GettingBuiltBehavior;
class Object;

class GettingBuiltBehaviorInterface
{
public:
	virtual GettingBuiltBehavior *gbbSlot00() = 0;		// 0
	virtual void gbbSlot01(Bool) = 0;			// 1
	virtual void gbbSlot02() = 0;				// 2
	virtual void gbbSlot03(Object *) = 0;		// 3
	virtual void gbbSlot04(Bool) = 0;			// 4
	virtual void gbbSlot05() = 0;				// 5
	virtual UnsignedByte gbbSlot06() const = 0;	// 6
	virtual Bool gbbSlot07(Object *) = 0;		// 7
	virtual Bool gbbSlot08() = 0;				// 8
	virtual Bool gbbSlot09() = 0;				// 9: true when workerName is empty
	virtual void gbbSlot10(Bool) = 0;			// 10
	virtual UnsignedByte gbbSlot11() const = 0;	// 11
	virtual Real gbbSlot12(Object *) = 0;		// 12
	virtual double gbbSlot13() const = 0;		// 13
	virtual UnsignedByte gbbSlot14() const = 0;	// 14
	virtual UnsignedByte gbbSlot15() const = 0;	// 15
	virtual UnsignedByte gbbSlot16() const = 0;	// 16
	virtual void gbbSlot17(Int) = 0;			// 17
	virtual void gbbSlot18(Object *) = 0;		// 18
	virtual Bool gbbSlot19() = 0;				// 19
	virtual Real gbbSlot20(Object *) = 0;		// 20
	virtual void gbbSlot21(Int) = 0;			// 21
	virtual Bool gbbSlot22(Object *) = 0;		// 22
	virtual Bool gbbSlot23(Int) = 0;			// 23
	virtual void gbbSlot24() = 0;				// 24
	virtual Bool gbbSlot25() = 0;				// 25
	virtual void gbbSlot26() = 0;				// 26
};

#endif
