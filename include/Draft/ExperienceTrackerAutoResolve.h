#pragma once
#include "GameLogic/ExperienceTracker.h"

class ExperienceTrackerAutoResolve : public ExperienceTracker
{
public:
	virtual ~ExperienceTrackerAutoResolve();
	virtual const char *GetSnapshotName() const;
	virtual void applyLevel(const ExperienceLevel *level, Bool showEffects);

protected:
	virtual void xfer(Xfer *xfer);
};
