#pragma once
#ifndef BFME2_PARTICLEUPDATEMODULESNAPSHOTS_H
#define BFME2_PARTICLEUPDATEMODULESNAPSHOTS_H

#include "Common/Snapshot.h"

class RenderObjectUpdateModule : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class ParticleLifeEventModule : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class RenderObjectParticleUpdateModule : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class ParticleTerrainCollisionModule : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
