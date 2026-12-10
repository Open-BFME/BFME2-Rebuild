// AISpecialPowerElendil.h: the skirmish AI rule that fires the Elendil power when the source is
// hurt and enemies around it outnumber the allies. activate and shouldActivate are vtable slots 5
// and 6; the four slots between the destructor and activate are not recovered.
#pragma once

#include "Common/GameType.h"

class Object;

class AISpecialPowerElendil
{
public:
	virtual ~AISpecialPowerElendil();
	virtual void unrecoveredSlot1();
	virtual void unrecoveredSlot2();
	virtual void unrecoveredSlot3();
	virtual void unrecoveredSlot4();
	virtual void activate(Object *source);
	virtual bool shouldActivate(Object *source);

private:
	Real getRadius() const { return m_radius; }

	UnsignedByte m_unrecovered[0x10];
	Real m_radius;
};
