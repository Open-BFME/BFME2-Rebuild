// MissionStats.h: per-mission kill/loss counters (Common/RTS), saved through Snapshot::xfer.
#pragma once
#include "Common/GameType.h"
#include "Common/Snapshot.h"

class Xfer;

enum { MISSION_STATS_PLAYER_COUNT = 20 };

class MissionStats : public Snapshot
{
public:
	Int m_unitsKilled[MISSION_STATS_PLAYER_COUNT];		// +0x4
	Int m_unitsLost;									// +0x54
	Int m_buildingsKilled[MISSION_STATS_PLAYER_COUNT];	// +0x58
	Int m_buildingsLost;								// +0xA8

	void rva004F597F();

protected:
	virtual void loadPostProcess() {}
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);
};
