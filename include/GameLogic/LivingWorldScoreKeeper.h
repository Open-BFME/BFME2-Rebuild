// LivingWorldScoreKeeper.h: a campaign player's running score across battles.
#pragma once
#ifndef BFME2_LIVINGWORLDSCOREKEEPER_H
#define BFME2_LIVINGWORLDSCOREKEEPER_H

class CountInputPrefix;
class ScoreKeeper;

class LivingWorldScoreKeeper
{
public:
	// The table's other slots are shared bodies whose owners are not recovered yet.
	virtual void event7_3(CountInputPrefix *prefix, void *data);

	// Player::accumulateRTSBattleStatsIntoLivingWorldScoreKeeper hands it the player's RTS score keeper.
	void rva004EE950(ScoreKeeper *scoreKeeper);
};

#endif
