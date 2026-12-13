// DefaultParticleAlphaModuleInfo: snapshot carrier for the default particle alpha module.
#pragma once
#ifndef BFME2_DEFAULTPARTICLEALPHAMODULEINFO_H
#define BFME2_DEFAULTPARTICLEALPHAMODULEINFO_H

#include "Common/Snapshot.h"

class DefaultParticleAlphaModuleInfo : public Snapshot
{
protected:
	virtual const char *GetSnapshotName() const;
};

#endif
