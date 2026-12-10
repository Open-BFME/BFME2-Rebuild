// FXParticleSystem/SphereEmissionVolumeModuleTemplate.h: the template for the
// sphere-shaped emission volume module of BFME 2's particle system.
//
// Retail facts (game.dat 1.06):
// - The INI field table names IsHollow, a Bool at +0x0C, and Radius, a Real at
//   +0x10.
// - The data between the vtable pointer and +0x0C is not recovered, and only
//   the destructor slot is declared; the later virtual slots are not recovered
//   here.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_SPHEREEMISSIONVOLUMEMODULETEMPLATE_H
#define BFME2_FXPARTICLESYSTEM_SPHEREEMISSIONVOLUMEMODULETEMPLATE_H

#include "Common/Coord3D.h"

class INI;

namespace FXParticleSystem {

class SphereEmissionVolumeModuleTemplate
{
public:
	virtual ~SphereEmissionVolumeModuleTemplate();

	void parse(INI *ini);

protected:
	unsigned char m_unknown04[0x8];
	bool m_isHollow;
	Real m_radius;
};

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_SPHEREEMISSIONVOLUMEMODULETEMPLATE_H
