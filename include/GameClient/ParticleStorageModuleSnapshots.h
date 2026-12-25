#pragma once
#ifndef BFME2_PARTICLESTORAGEMODULESNAPSHOTS_H
#define BFME2_PARTICLESTORAGEMODULESNAPSHOTS_H

#include "Common/Snapshot.h"

class GPUParticleSystemStorageModule : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class TerrainFireSystemStorageModule : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
