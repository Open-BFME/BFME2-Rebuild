// AIDifficulty.h: the per-difficulty tuning rows kept in SkirmishAIManager and the two gates that read them. Each gate
// rolls a chance expressed as numerator over denominator.
#pragma once
#ifndef BFME2_AIDIFFICULTY_H
#define BFME2_AIDIFFICULTY_H

#include "Common/GameType.h"

class Player;

struct AIDifficultyEntry
{
	Int m_unk0x00;
	Int m_economyUpgradeNumerator;
	Int m_economyUpgradeDenominator;
	Int m_unk0x0C;
	Int m_unk0x10;
	Int m_offensiveTacticNumerator;
	Int m_offensiveTacticDenominator;
	UnsignedInt m_economyUpgradeTeamLimit;
};
typedef char AIDifficultyEntrySize[(sizeof(AIDifficultyEntry) == 0x20) ? 1 : -1];

class AIDifficulty
{
public:
	Bool allowEconomyUpgrade(Player *player);
	Bool allowOffensiveTactic(Player *player);
};

#endif
