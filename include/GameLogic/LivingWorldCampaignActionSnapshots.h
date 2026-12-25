#pragma once
#ifndef BFME2_LIVINGWORLDCAMPAIGNACTIONSNAPSHOTS_H
#define BFME2_LIVINGWORLDCAMPAIGNACTIONSNAPSHOTS_H

#include "Common/Snapshot.h"

class MoveArmy : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class SetPlayerControlOfArmy : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
