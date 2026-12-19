// LightningEmissionModuleTemplate: category 5 module template holding the
// parsed lightning emission values. Same shape as the other category templates:
// two vtable pointers, then the info base.
#pragma once
#include "GameClient/FXParticleSystem/LightningEmissionInfo.h"
#include "GameClient/FXParticleSystem/OrthoEmissionVelocity.h"

class File;

namespace FXParticleSystem {

class LightningEmissionModuleTemplate : public CategoryModuleTemplate<5>, public LightningEmissionInfo {
public:
	LightningEmissionModuleTemplate();
	LightningEmissionModuleTemplate(const LightningEmissionModuleTemplate &that);
	LightningEmissionModuleTemplate &operator=(const LightningEmissionModuleTemplate &that);

	virtual void writeINI(File &file, unsigned int indent) const;
};

} // namespace FXParticleSystem
