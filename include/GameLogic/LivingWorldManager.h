// LivingWorldManager.h: War of the Ring client-side manager singleton (TheLivingWorldManager).
#pragma once
#ifndef BFME2_LIVINGWORLDMANAGER_H
#define BFME2_LIVINGWORLDMANAGER_H

#include <stddef.h>
#include "Common/OpaqueRefElement4.h"
#include "Common/SubsystemInterface.h"

class LivingWorldRegionEffectsManager;

class LivingWorldManager : public SubsystemInterface
{
public:
	LivingWorldManager();
	virtual ~LivingWorldManager();
	virtual void init();
	virtual void update();

	Bool isWarOfTheRingRunning();
	void resetMapCamera();
	void toggleMouseCoordinates();
	void onEnterMap();

	void SetUpRegionEffectsManager();
	void rva0021427A(); // LANAPI::OnWOTRGameStart calls it before the War of the Ring game starts

	unsigned char m_unk00C[0x14 - sizeof(SubsystemInterface)];
	unsigned char m_mapInfo[0xDC]; // filled by LivingWorldMapInfoFields
	float m_spawnArmyMoveSpeed; // default SpawnArmy move speed (read by the SpawnArmy constructor)
	unsigned char m_mapInfoTail[0x164 - 0xF4];
	OpaqueRefElement4 m_enterMapSound;
	unsigned char m_unk0x168[0x1C4 - 0x168];
	bool m_mapInfoLoaded;
	unsigned char m_unk1C5[0x268 - 0x1C5];
	LivingWorldRegionEffectsManager *m_regionEffectsManager;
	unsigned char m_unk0x26C[0x2C0 - 0x26C];
	Bool m_unk0x2C0;
	unsigned char m_unk0x2C1[0x2C8 - 0x2C1];
	Bool m_showMouseCoordinates;
};
typedef char LivingWorldManagerMapInfoOffset[offsetof(LivingWorldManager, m_mapInfo) == 0x14 ? 1 : -1];
typedef char LivingWorldManagerMoveSpeedOffset[offsetof(LivingWorldManager, m_spawnArmyMoveSpeed) == 0xF0 ? 1 : -1];
typedef char LivingWorldManagerEnterMapSoundOffset[offsetof(LivingWorldManager, m_enterMapSound) == 0x164 ? 1 : -1];
typedef char LivingWorldManagerMapInfoLoadedOffset[offsetof(LivingWorldManager, m_mapInfoLoaded) == 0x1C4 ? 1 : -1];
typedef char LivingWorldManagerEffectsOffset[offsetof(LivingWorldManager, m_regionEffectsManager) == 0x268 ? 1 : -1];
typedef char LivingWorldManagerCameraFlagOffset[offsetof(LivingWorldManager, m_unk0x2C0) == 0x2C0 ? 1 : -1];
typedef char LivingWorldManagerMouseCoordinatesOffset[offsetof(LivingWorldManager, m_showMouseCoordinates) == 0x2C8 ? 1 : -1];

extern LivingWorldManager *TheLivingWorldManager;

#endif
