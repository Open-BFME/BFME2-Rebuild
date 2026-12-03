// Retail constructor installs its own table over AITacticOffensive; the class adds no members.
#pragma once
#ifndef BFME2_AISIMPLEATTACKTACTIC_H
#define BFME2_AISIMPLEATTACKTACTIC_H

#include "GameLogic/SkirmishAI/AITacticKinds.h"

class AISimpleAttackTactic : public AITacticOffensive
{
public:
	AISimpleAttackTactic();
	virtual ~AISimpleAttackTactic();
	virtual Bool canRun(void *request);
	virtual void cleanUp() {}
	virtual void run();
	virtual void update();
	virtual AITactic *create();
};
// Size matches the base class.
typedef char AISimpleAttackTactic_size[(sizeof(AISimpleAttackTactic) == 0x58) ? 1 : -1];

#endif
