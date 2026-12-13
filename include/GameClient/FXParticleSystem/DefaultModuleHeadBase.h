#pragma once
#ifndef BFME2_DEFAULT_MODULE_HEAD_BASE_H
#define BFME2_DEFAULT_MODULE_HEAD_BASE_H

#include <stddef.h>
#include "GameClient/ParticleSys.h"

// Common head of the default FX particle modules: a handle to the particle system
// the module drives, followed by an int the constructor copies from its second
// argument. No reader of that int is known yet.
class DefaultModuleHeadBase
{
public:
	DefaultModuleHeadBase(const ParticleSystemHandle &handle, int value);
	virtual ~DefaultModuleHeadBase();
	virtual void vslot1() = 0;

	ParticleSystemHandle m_handle;							// +0x04
	int m_unk0x10;											// +0x10
};
typedef char DefaultModuleHeadBase_size[(sizeof(DefaultModuleHeadBase) == 0x14) ? 1 : -1];
typedef char DefaultModuleHeadBase_off_m_handle[(offsetof(DefaultModuleHeadBase, m_handle) == 0x4) ? 1 : -1];
typedef char DefaultModuleHeadBase_off_m_unk0x10[(offsetof(DefaultModuleHeadBase, m_unk0x10) == 0x10) ? 1 : -1];

#endif
