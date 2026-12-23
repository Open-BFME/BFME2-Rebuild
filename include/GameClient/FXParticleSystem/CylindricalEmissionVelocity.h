// FXParticleSystem/CylindricalEmissionVelocity.h: the cylindrical emission velocity
// module template and the parsed values it holds.
//
// Retail facts (game.dat 1.06):
// - The template is a category 4 module template (the ledger's
//   ConcreteModuleClass<ModuleTag<4, CYLINDRICAL_EMISSION_VELOCITY_MODULE_KEY, ...>>)
//   with the Info base after its two vtable pointers, as for the ortho
//   emission velocity template.
// - The template's INI field table "Radial", "Normal" puts the values at +0xC
//   and +0x18, right behind the Info vptr at +0x8.
// - Retail Info slots 0x4, 0x8 and 0xC are EmissionVelocityInfo's empty
//   loadPostProcess, GetSnapshotName and DoXfer; the Info overrides only its
//   destructor.
// - Template vtable slots 0x4 and 0x8 are __purecall: clone and createModule.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_CYLINDRICALEMISSIONVELOCITY_H
#define BFME2_FXPARTICLESYSTEM_CYLINDRICALEMISSIONVELOCITY_H

#include <stddef.h>
#include "Common/RandomValue.h"
#include "GameClient/FXParticleSystem/OrthoEmissionVelocity.h"

class File;
class INI;

namespace FXParticleSystem {

class CylindricalEmissionVelocityInfo : public EmissionVelocityInfo {
public:
	CylindricalEmissionVelocityInfo();

	GameClientRandomVariable m_radial;
	GameClientRandomVariable m_normal;
};

class CylindricalEmissionVelocityModuleTemplate : public CategoryModuleTemplate<4>, public CylindricalEmissionVelocityInfo {
public:
	virtual void writeINI(File &file, unsigned int indent) const;

	void parse(INI *ini);
};

} // namespace FXParticleSystem

typedef char CylindricalEmissionVelocityInfoNormalOffset[(offsetof(FXParticleSystem::CylindricalEmissionVelocityInfo, m_normal) == 0x10) ? 1 : -1];

#endif // BFME2_FXPARTICLESYSTEM_CYLINDRICALEMISSIONVELOCITY_H
