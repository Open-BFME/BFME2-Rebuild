// AISpecialPowerSelfAoEHealHeros.h: the skirmish AI rule for a self-centred area heal
// for heroes. The class name is the source file name retail passes to the logic random
// generator. activate and shouldActivate are vtable slots 5 and 6; the four slots
// between the destructor and activate are not recovered.
#pragma once

#include "Common/GameType.h"

class Object;

class AISpecialPowerSelfAoEHealHeros
{
public:
	virtual ~AISpecialPowerSelfAoEHealHeros();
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
