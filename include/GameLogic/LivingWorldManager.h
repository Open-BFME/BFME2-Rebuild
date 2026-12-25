// LivingWorldManager.h: War of the Ring client-side manager singleton (TheLivingWorldManager).
#pragma once
#ifndef BFME2_LIVINGWORLDMANAGER_H
#define BFME2_LIVINGWORLDMANAGER_H

#include <stddef.h>
#include "Common/SubsystemInterface.h"
#include "Common/Vector.h"

class AsciiString;
class Coord3D;
class LivingWorldAnimObject;
class LivingWorldRegionEffectsManager;
class LivingWorldVisual;

class LivingWorldManager : public SubsystemInterface
{
public:
	LivingWorldManager();
	virtual ~LivingWorldManager();
	virtual void init();
	virtual void update();

	void SetUpRegionEffectsManager();
	void rva00211494();	// calls startFade on the visuals
	void rva00211505();	// creates the visuals of the animated objects
	void rva00211589();	// deletes them again
	void rva002118C2();	// destroys the particle systems of the visuals
	LivingWorldAnimObject *rva002120C2(const AsciiString &name);	// finds an animated object, null when none has the name
	void rva00212183(const AsciiString &name, const Coord3D *position);	// moves an animated object
	void rva0021427A(); // LANAPI::OnWOTRGameStart calls it before the War of the Ring game starts

	unsigned char m_unk00C[0x14 - sizeof(SubsystemInterface)];
	unsigned char m_mapInfo[0xDC]; // filled by LivingWorldMapInfoFields
	float m_spawnArmyMoveSpeed; // default SpawnArmy move speed (read by the SpawnArmy constructor)
	unsigned char m_mapInfoTail[0xD0]; // rest of the map info block
	bool m_mapInfoLoaded;
	unsigned char m_unk1C5[0x234 - 0x1C5];
	_STL::vector<LivingWorldVisual *> m_unk234;
	_STL::vector<LivingWorldVisual *> m_unk240;
	_STL::vector<LivingWorldAnimObject *> m_animObjects;
	unsigned char m_unk258[0x268 - 0x258];
	LivingWorldRegionEffectsManager *m_regionEffectsManager;
};
typedef char LivingWorldManagerMapInfoOffset[offsetof(LivingWorldManager, m_mapInfo) == 0x14 ? 1 : -1];
typedef char LivingWorldManagerMoveSpeedOffset[offsetof(LivingWorldManager, m_spawnArmyMoveSpeed) == 0xF0 ? 1 : -1];
typedef char LivingWorldManagerMapInfoLoadedOffset[offsetof(LivingWorldManager, m_mapInfoLoaded) == 0x1C4 ? 1 : -1];
typedef char LivingWorldManagerAnimObjectsOffset[offsetof(LivingWorldManager, m_animObjects) == 0x24C ? 1 : -1];
typedef char LivingWorldManagerEffectsOffset[offsetof(LivingWorldManager, m_regionEffectsManager) == 0x268 ? 1 : -1];

extern LivingWorldManager *TheLivingWorldManager;

#endif
