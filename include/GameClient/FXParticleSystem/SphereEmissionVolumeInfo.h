// FXParticleSystem/SphereEmissionVolumeInfo.h: the parsed values for the
// sphere-shaped emission volume of BFME 2's particle system.
//
// The hollow flag belongs to the emission volume base; the radius declared
// below is the sphere's own parsed value, cleared by the default
// constructor and copied by the assignment below.
//
// Virtual table, slot by slot: the deleting destructor (slot 0) runs the
// scalar destructor and frees the object when asked, LoadPostProcess
// (slot 1) does nothing, GetSnapshotName (slot 2) returns the inherited
// base snapshot name, and DoXfer (slot 3) does nothing. Slots 1 to 3 are
// inherited unchanged from the base, so they are not redeclared here.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_SPHEREEMISSIONVOLUMEINFO_H
#define BFME2_FXPARTICLESYSTEM_SPHEREEMISSIONVOLUMEINFO_H

#include "GameClient/FXParticleSystem/EmissionVolumeInfo.h"

namespace FXParticleSystem {

class SphereEmissionVolumeInfo : public EmissionVolumeInfo
{
public:
	SphereEmissionVolumeInfo();
	SphereEmissionVolumeInfo(const SphereEmissionVolumeInfo &other);
	SphereEmissionVolumeInfo &operator=(const SphereEmissionVolumeInfo &other);
	virtual ~SphereEmissionVolumeInfo();

	float m_radius;
};

typedef char SphereEmissionVolumeInfoSize[(sizeof(SphereEmissionVolumeInfo) == 12) ? 1 : -1];

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_SPHEREEMISSIONVOLUMEINFO_H
