#pragma once
#ifndef BFME2_FXPARTICLESNAPSHOTS_H
#define BFME2_FXPARTICLESNAPSHOTS_H

#include "Common/Snapshot.h"

class FXParticleInfo : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

class FXParticle : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
