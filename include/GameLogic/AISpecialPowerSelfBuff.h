// AISpecialPowerSelfBuff.h: the skirmish AI rule for a self buff, fired when the source is
// badly hurt or enemies near it outnumber its allies. activate and shouldActivate are vtable
// slots 5 and 6; slots 7 and 8 judge one nearby object as an enemy and as an ally worth counting.
// The four slots between the destructor and activate are not recovered.
#pragma once

#include "Common/GameType.h"

class Object;

class AISpecialPowerSelfBuff
{
public:
	virtual ~AISpecialPowerSelfBuff();
	virtual void unrecoveredSlot1();
	virtual void unrecoveredSlot2();
	virtual void unrecoveredSlot3();
	virtual void unrecoveredSlot4();
	virtual void activate(Object *source);
	virtual bool shouldActivate(Object *source);
	virtual bool countsAsEnemy(Object *other);
	virtual bool countsAsAlly(Object *other);
};
