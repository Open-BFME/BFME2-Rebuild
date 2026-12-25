#pragma once
#ifndef BFME2_DEFAULTPARTICLEMODULESNAPSHOTS_H
#define BFME2_DEFAULTPARTICLEMODULESNAPSHOTS_H

#include "Common/Snapshot.h"

class DefaultParticleColorModuleInfo : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class DefaultParticlePhysicsModuleInfo : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class DefaultParticleUpdateModuleInfo : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
