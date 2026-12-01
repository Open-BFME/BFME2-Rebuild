// LivingWorldManager.h: War of the Ring client-side manager singleton (TheLivingWorldManager).
#pragma once
#ifndef BFME2_LIVINGWORLDMANAGER_H
#define BFME2_LIVINGWORLDMANAGER_H

#include <stddef.h>
#include "Common/SubsystemInterface.h"

class LivingWorldRegionEffectsManager;

class LivingWorldManager : public SubsystemInterface
{
public:
	LivingWorldManager();
	virtual ~LivingWorldManager();
	virtual void init();
	virtual void update();

	void SetUpRegionEffectsManager();

	unsigned char m_unk00C[0x268 - sizeof(SubsystemInterface)];
	LivingWorldRegionEffectsManager *m_regionEffectsManager;
};
typedef char LivingWorldManagerEffectsOffset[offsetof(LivingWorldManager, m_regionEffectsManager) == 0x268 ? 1 : -1];

extern LivingWorldManager *TheLivingWorldManager;

#endif
