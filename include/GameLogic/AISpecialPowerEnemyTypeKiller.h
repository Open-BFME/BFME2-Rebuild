// AISpecialPowerEnemyTypeKiller.h: the skirmish AI rule that picks the weakest enemy of the
// wanted kinds near the source and targets it. activate and shouldActivate are vtable slots 5
// and 6; slot 7 adds the wanted kinds to the mask, slot 8 judges one candidate. The four slots
// between the destructor and activate are not recovered.
#pragma once

#include "Common/BitFlags.h"
#include "GameLogic/AISpecialPower.h"

class Object;

// Retail's helper that tells whether the source's AI is attacking something.
bool __stdcall sourceHasVictim(Object *source);

class AISpecialPowerEnemyTypeKiller : public AISpecialPowerTargetEnemy
{
public:
	virtual ~AISpecialPowerEnemyTypeKiller();
	virtual void unrecoveredSlot1();
	virtual void unrecoveredSlot2();
	virtual void unrecoveredSlot3();
	virtual void unrecoveredSlot4();
	virtual void activate(Object *source);
	virtual bool shouldActivate(Object *source);
	virtual void addWantedKinds();
	virtual bool isWantedTarget(Object *source, Object *candidate);

	KindOfMaskType m_wantedKinds;	// +0x20

private:
	Real getRadius() const { return m_unk0x10; }
};
typedef char AISpecialPowerEnemyTypeKiller_off_m_wantedKinds[(offsetof(AISpecialPowerEnemyTypeKiller, m_wantedKinds) == 0x20) ? 1 : -1];
