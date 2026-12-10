// AISpecialPowerToggleMounted.h: the skirmish AI rule that toggles between mounted and
// dismounted. activate and shouldActivate are vtable slots 5 and 6; the four slots between the
// destructor and activate are not recovered.
#pragma once

#include "Common/GameType.h"

class Object;

class AISpecialPowerToggleMounted
{
public:
	virtual ~AISpecialPowerToggleMounted();
	virtual void unrecoveredSlot1();
	virtual void unrecoveredSlot2();
	virtual void unrecoveredSlot3();
	virtual void unrecoveredSlot4();
	virtual void activate(Object *source);
	virtual bool shouldActivate(Object *source);
};
