// AIUpgradeHeuristicFactoryUnlock.h: the upgrade heuristic for upgrades that unlock units, SIZE 0x14 (the allocation its
// creator makes). The first virtual has only its ledger placeholder name; it ignores its argument.
#pragma once
#ifndef BFME2_AIUPGRADEHEURISTICFACTORYUNLOCK_H
#define BFME2_AIUPGRADEHEURISTICFACTORYUNLOCK_H

#include "Common/Vector.h"

class AIUpgrade;
class ThingTemplate;

class AIUpgradeHeuristicFactoryUnlock
{
public:
	virtual int rva005DA67F(int unused);
	virtual ~AIUpgradeHeuristicFactoryUnlock();

	AIUpgrade *m_upgrade;	// +0x04
	_STL::vector<const ThingTemplate *> m_unlockedTemplates;	// +0x08 the units the upgrade unlocks
};
typedef char AIUpgradeHeuristicFactoryUnlockSize[(sizeof(AIUpgradeHeuristicFactoryUnlock) == 0x14) ? 1 : -1];

#endif
