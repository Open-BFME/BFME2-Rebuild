// AIUpgrade.h: an upgrade the skirmish AI can ask to have built, and the derived
// upgrade which chooses a heuristic to rate itself.
#pragma once
#ifndef BFME2_AIUPGRADE_H
#define BFME2_AIUPGRADE_H

#include <stddef.h>
#include "GameLogic/SkirmishAI/AIBuildable.h"

class Rva005DAA36;
class CommandButton;

class AIUpgrade : public AIBuildable
{
public:
	AIUpgrade();
	virtual ~AIUpgrade();

	virtual void vslot5() {}
	virtual float getCostPerTick(void *context);
	virtual Coord3D getLocation() const;
	virtual Bool vslot14() const { return false; }
	virtual Bool vslot15(Player *player);
	virtual Int vslot16(Player *player);

	Bool isWaitingToBuild();	// wanted, and the producer is missing or not already researching it
	void requestIfWaiting();

protected:
	Int m_unk0x2C;
	const CommandButton *m_commandButton;
};
typedef char AIUpgradeSize[(sizeof(AIUpgrade) == 0x34) ? 1 : -1];

class Rva005970ED : public AIUpgrade
{
public:
	void rva00597123();	// deletes the current heuristic if it was allocated
	void rva0059717F(Int heuristicType);	// replaces the current heuristic

protected:
	Bool m_unk0x34;
	Rva005DAA36 *m_heuristic;
	Int m_heuristicType;
	Int m_heuristicResult;
};

#endif
