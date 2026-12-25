#pragma once
#ifndef BFME2_DELAYEDREGIONFLASHMODULE_H
#define BFME2_DELAYEDREGIONFLASHMODULE_H

#include "Common/Snapshot.h"

class DelayedRegionFlashModule : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
