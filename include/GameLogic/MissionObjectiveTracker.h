#pragma once
#ifndef BFME2_MISSIONOBJECTIVETRACKER_H
#define BFME2_MISSIONOBJECTIVETRACKER_H

#include "Common/AsciiString.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"

struct BfmeStringRecord00426A5B
{
	AsciiString m_name;
	bool m_flag0;
	bool m_flag1;
	bool m_flag2;

	BfmeStringRecord00426A5B();
	BfmeStringRecord00426A5B(const BfmeStringRecord00426A5B &other);
	BfmeStringRecord00426A5B &operator=(const BfmeStringRecord00426A5B &other);
};

// The constructor 0x00426713 builds SubsystemInterface at +0 and stores a Snapshot table at +0xC. Only the bases are
// declared, so the class must not be constructed from this header.
class MissionObjectiveTracker : public SubsystemInterface, public Snapshot
{
};

extern MissionObjectiveTracker *TheMissionObjectiveTracker;	// VA 0x00E031E8

#endif
