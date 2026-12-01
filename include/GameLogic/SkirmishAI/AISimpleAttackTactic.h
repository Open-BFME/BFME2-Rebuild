// Retail constructor installs table 0x00C71F80 over AITacticOffensive; the class adds no members.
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
	virtual void cleanUp() {} // native 0x000B3FD0
	virtual void run();
	virtual void update();
	virtual AITactic *create();
};
// SIZE 0x58
typedef char AISimpleAttackTactic_size[(sizeof(AISimpleAttackTactic) == 0x58) ? 1 : -1];

#endif
