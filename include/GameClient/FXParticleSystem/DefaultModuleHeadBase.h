#pragma once
#ifndef BFME2_DEFAULT_MODULE_HEAD_BASE_H
#define BFME2_DEFAULT_MODULE_HEAD_BASE_H

#include <stddef.h>
#include "GameClient/ParticleSys.h"

namespace FXParticleSystem {
class ModuleTemplate;
}

// Common head of the default FX particle modules: a handle to the particle system
// the module drives, followed by the template the module is made from. The wind and
// point-emission constructors pass their own templates down to this constructor.
class DefaultModuleHeadBase
{
public:
	DefaultModuleHeadBase(const ParticleSystemHandle &handle, const FXParticleSystem::ModuleTemplate *moduleTemplate);
	virtual ~DefaultModuleHeadBase();
	virtual void vslot1() = 0;

	ParticleSystemHandle m_handle;							// +0x04
	const FXParticleSystem::ModuleTemplate *m_unk0x10;		// +0x10
};
typedef char DefaultModuleHeadBase_size[(sizeof(DefaultModuleHeadBase) == 0x14) ? 1 : -1];
typedef char DefaultModuleHeadBase_off_m_handle[(offsetof(DefaultModuleHeadBase, m_handle) == 0x4) ? 1 : -1];
typedef char DefaultModuleHeadBase_off_m_unk0x10[(offsetof(DefaultModuleHeadBase, m_unk0x10) == 0x10) ? 1 : -1];

#endif
