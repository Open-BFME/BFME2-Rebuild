#pragma once
#ifndef BFME2_LIVINGWORLDBUILDINGNUGGETSPAWNARMY_H
#define BFME2_LIVINGWORLDBUILDINGNUGGETSPAWNARMY_H

#include "Common/Snapshot.h"
#include "Common/Vector.h"

class LivingWorldBuilding;
class LivingWorldPlayer;

// One 0x58-byte production entry; only the unit identifier is recovered.
struct SpawnArmyProductionEntry
{
	SpawnArmyProductionEntry &operator=(const SpawnArmyProductionEntry &other);

	unsigned char m_unk0x00[0x4C];
	int m_unitID;				// +0x4C
	unsigned char m_unk0x50[0x58 - 0x50];
};

// The 0x4C field is the unit identifier; the rest of the record is not recovered.
struct SpawnArmyUnitSource
{
	unsigned char m_unk0x00[0x4C];
	int m_unitID;				// +0x4C
};

class SpawnArmyNuggetProductionList
{
public:
	bool hasEntries() const;
	bool findEntry(int unitID, SpawnArmyProductionEntry *out);

	unsigned char m_unk0x00[0x08];
	_STL::vector<SpawnArmyProductionEntry> m_entries;	// +0x08
	unsigned int m_maxQueued;				// +0x14
};

class SpawnArmyNuggetBase : public Snapshot
{
public:
	LivingWorldPlayer *getOwningPlayer();
	LivingWorldBuilding *m_building;				// +0x04
	SpawnArmyNuggetProductionList *m_production;			// +0x08
};

class SpawnArmyNuggetQueue
{
public:
	virtual void queueVfunc0x00();
	virtual void queueVfunc0x04();
	virtual bool hasProduction();
	virtual void queueVfunc0x0C();
	virtual bool findEntry(int, SpawnArmyProductionEntry *);
	virtual bool queueVfunc0x14(int);
	virtual bool queueVfunc0x18(const SpawnArmyUnitSource *);
	virtual bool canQueueUnit(int);
	virtual bool queueVfunc0x20(const SpawnArmyUnitSource *);
	virtual void queueVfunc0x24(int);
	virtual void removeQueued(int);

	unsigned char m_unk0x04[0x10];
	_STL::vector<int> m_queued;	// +0x14
};

class LivingWorldBuildingNuggetSpawnArmy : public SpawnArmyNuggetBase, public SpawnArmyNuggetQueue
{
public:
	virtual bool hasProduction();
	virtual bool findEntry(int unitID, SpawnArmyProductionEntry *out);
	virtual void removeQueued(int id);

protected:
	virtual const char *GetSnapshotName() const;
};

#endif
