// ParticleTerrainCollisionModuleInfo: snapshot carrier for the particle terrain collision module.
#pragma once
#ifndef BFME2_PARTICLETERRAINCOLLISIONMODULEINFO_H
#define BFME2_PARTICLETERRAINCOLLISIONMODULEINFO_H

#include "Common/Snapshot.h"

class ParticleTerrainCollisionModuleInfo : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
