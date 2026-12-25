#pragma once
#ifndef BFME2_PARTICLEDRAWMODULESNAPSHOTS_H
#define BFME2_PARTICLEDRAWMODULESNAPSHOTS_H

#include "Common/Snapshot.h"

class StreakDrawModule : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class QuadDrawModule : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class ButterflyDrawModule : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class GpuDrawModule : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
