// Constructor 0x00362DBD stores the Drawable at +0x4 and builds nine
// 0x44-byte BuffInstances at +0x8. Snapshot table 0x00817088 has four slots.
#pragma once
#ifndef BFME2_BUFF_MANAGER_H
#define BFME2_BUFF_MANAGER_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameClient/BuffInstance.h"

class Drawable;
class ThingTemplate;
class Xfer;
class ModuleData;
class Coord3D;

// One record of the table at 0x009C0138 (map name g_00DC0138): TurnOnBuff 0x003627F9 selects the
// buff's sub type from +4 (1 normal, 2 glow outline); the mask word at +0 is read by 0x0036276F.
struct BuffTypeConfig
{
	unsigned int mask;										// +0x00
	int subtype;											// +0x04
};
extern BuffTypeConfig g_00DC0138[9];

// While BuffManager::DoXfer 0x00362702 transfers its instances this holds the manager's drawable (+4), and
// BuffInstance::DoXfer 0x003628D3 passes it to BuffLogic::addBuff when it restores a glow effect; it is cleared after.
extern Drawable *TheBuffXferDrawable;

// 0x00239FE4 is the call that ends the constructor: it registers the new manager with TheGameClient (the
// global at 0x00DFE77C). GameClient.cpp still has it as a placeholder row of this class, so the constructor
// calls it through the placeholder until that row is renamed onto GameClient.
class Rva00239FE4
{
public:
	void rva00239FE4(const ModuleData *buffManager);
};

class BuffManager : public Snapshot
{
public:
	BuffManager(Drawable *drawable);								// 0x00362DBD
	virtual ~BuffManager();									// Slot 0 (restores Snapshot's table)
	void TurnOffBuff(int type, bool immediate);
	void TurnOnBuff(int type, const ThingTemplate *thingTemplate, int duration, int color, float intensity);
	void SetHidden(bool hidden);
	void SetPosition(const Coord3D &position);
	void Update(UnsignedInt frame, bool updateInstances);
	void RefreshSuppression();

protected:
	friend class Drawable;									// Drawable::loadPostProcess forwards to slot 1
	virtual void loadPostProcess() {}						// slot 1; the shared empty body 0x000B3FD0 (retail table 0x00C17088 has 4 slots)
	virtual const char *GetSnapshotName() const;			// (slot 2)
	virtual void xfer(Xfer *xfer);						// 0x00362702 (slot 3)

public:
	Drawable *m_drawable;										// +0x04
	BuffInstance m_buffs[9];								// +0x08
};
// SIZE 0x26C
typedef char BuffManager_size[(sizeof(BuffManager) == 0x26C) ? 1 : -1];

#endif
