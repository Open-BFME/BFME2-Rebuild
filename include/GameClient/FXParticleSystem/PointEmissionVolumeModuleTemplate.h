// FXParticleSystem/PointEmissionVolumeModuleTemplate.h: the template for the
// point-shaped emission volume module of BFME 2's particle system.
//
// Retail facts (game.dat 1.06):
// - The INI field table names a single field, IsHollow, a Bool at +0x0C.
// - The data between the vtable pointer and +0x0C is not recovered, and only
//   the destructor slot is declared; the later virtual slots are not recovered
//   here.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_POINTEMISSIONVOLUMEMODULETEMPLATE_H
#define BFME2_FXPARTICLESYSTEM_POINTEMISSIONVOLUMEMODULETEMPLATE_H

class INI;

namespace FXParticleSystem {

class PointEmissionVolumeModuleTemplate
{
public:
	virtual ~PointEmissionVolumeModuleTemplate();

	void parse(INI *ini);

protected:
	unsigned char m_unknown04[0x8];
	bool m_isHollow;
};

} // namespace FXParticleSystem

#endif // BFME2_FXPARTICLESYSTEM_POINTEMISSIONVOLUMEMODULETEMPLATE_H
