#pragma once
#ifndef BFME2_PARTICLEMODULEINFOSNAPSHOTS_H
#define BFME2_PARTICLEMODULEINFOSNAPSHOTS_H

#include "Common/Snapshot.h"

class ParticleLifeEventModuleInfo : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class RenderObjectParticleUpdateModuleInfo : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class ParticleWindModuleInfo : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
