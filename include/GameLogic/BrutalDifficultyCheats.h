// BrutalDifficultyCheats.h: the build cost/time reductions granted to the Brutal skirmish AI, stored
// directly after the sixteen combat chain slots of the skirmish AI data.
#pragma once

#include "GameLogic/CombatChainEntry.h"

struct BrutalDifficultyCheats
{
	float m_buildCostReduction;
	float m_buildTimeReduction;

	BrutalDifficultyCheats()
	{
		m_buildCostReduction = 0.0f;
		m_buildTimeReduction = 0.1f;
	}
};

struct CombatChainTable
{
	CombatChainEntry m_chains[16];
	BrutalDifficultyCheats m_brutalCheats;
};
