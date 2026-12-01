// AIUnitBuilder.h: the unit-production half of the skirmish AI, SIZE 0x58, embedded at +0x38 of AIBuilder. A plain class
// with no virtual table. Only the members the implemented functions touch are typed; the rest is one gap.
#pragma once
#ifndef BFME2_AIUNITBUILDER_H
#define BFME2_AIUNITBUILDER_H

#include "Common/GameType.h"
#include "GameLogic/SkirmishAI/SkirmishAIManager.h"

class Player;

class AIUnitBuilder
{
public:
	Rva002A8AB1Record *getAI();	// the skirmish AI that owns the player
	bool rva0059802E();	// true while the owning AI is still in its first phase

	unsigned char m_unk0x00[0x30];
	Player *m_player;
	unsigned char m_unk0x34[0x24];
};
typedef char AIUnitBuilderSize[(sizeof(AIUnitBuilder) == 0x58) ? 1 : -1];

#endif
