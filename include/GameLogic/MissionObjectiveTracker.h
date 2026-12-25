#pragma once
#ifndef BFME2_MISSIONOBJECTIVETRACKER_H
#define BFME2_MISSIONOBJECTIVETRACKER_H

#include "Common/AsciiString.h"
#include "Common/Snapshot.h"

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

class MissionObjectiveTracker : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
