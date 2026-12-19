// LivingWorldScoreKeeper.h: a campaign player's running score across battles.
#pragma once
#ifndef BFME2_LIVINGWORLDSCOREKEEPER_H
#define BFME2_LIVINGWORLDSCOREKEEPER_H

#include "Common/Snapshot.h"

class CountInputPrefix;
class ScoreKeeper;

class LivingWorldScoreKeeper
{
public:
	// One turn's tallies, appended to the keeper's per-turn list at the end
	// of each turn. The Snapshot slots in retail order are: slot 0, the
	// inherited deleting destructor (it runs the Snapshot destructor and
	// frees the storage when asked); slot 1, loadPostProcess, empty because
	// nothing needs rebuilding after a load; slot 2, GetSnapshotName; and
	// slot 3, xfer of the version and the fields below in order. The field
	// names are placeholders: retail evidence shows their order and width
	// but no names for them.
	class PerTurnStats : public Snapshot
	{
	public:
		PerTurnStats();
		PerTurnStats(const PerTurnStats &other);

	protected:
		virtual void loadPostProcess() {}	// slot 1, empty

	public:
		virtual const char *GetSnapshotName() const;	// slot 2
		virtual void xfer(Xfer *xfer);					// slot 3

		short m_stat0;	// first field, after the virtual table pointer
		short m_stat1;	// second field
		short m_stat2;	// third field
	};

	// The table's other slots are shared bodies whose owners are not recovered yet.
	virtual void event7_3(CountInputPrefix *prefix, void *data);

	// Player::accumulateRTSBattleStatsIntoLivingWorldScoreKeeper hands it the player's RTS score keeper.
	void rva004EE950(ScoreKeeper *scoreKeeper);
};

typedef char PerTurnStatsSize[(sizeof(LivingWorldScoreKeeper::PerTurnStats) == 0xC) ? 1 : -1];

#endif
