#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_RENDEROBJECTUPDATEMODULETEMPLATE_H
#define BFME2_FXPARTICLESYSTEM_RENDEROBJECTUPDATEMODULETEMPLATE_H

#include "GameClient/FXParticleSystem/ModuleInfos.h"

class File;
class INI;

namespace FXParticleSystem {

// The constructor places the update info after the two category-template
// vtable pointers. The INI field table confirms the inherited member offsets.
class RenderObjectUpdateModuleTemplate : public CategoryModuleTemplate<2>, public RenderObjectUpdateModuleInfo {
public:
	void parse(INI *ini);
	virtual void writeINI(File &file, unsigned int indent) const;
};

} // namespace FXParticleSystem

#endif
