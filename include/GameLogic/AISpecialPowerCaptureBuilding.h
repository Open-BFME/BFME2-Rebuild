// AISpecialPowerCaptureBuilding.h: the skirmish AI rule that picks an enemy or neutral
// capturable structure near the source, free of nearby enemy heroes, and targets it.
// activate and shouldActivate are vtable slots 5 and 6; the four slots between the destructor
// and activate are not recovered.
#pragma once

#include "GameLogic/AISpecialPower.h"

class Object;

class AISpecialPowerCaptureBuilding : public AISpecialPowerTargetEnemy
{
public:
	virtual ~AISpecialPowerCaptureBuilding();
	virtual void unrecoveredSlot1();
	virtual void unrecoveredSlot2();
	virtual void unrecoveredSlot3();
	virtual void unrecoveredSlot4();
	virtual void activate(Object *source);
	virtual bool shouldActivate(Object *source);
};
