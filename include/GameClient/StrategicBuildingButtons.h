#pragma once

#include "Common/GameType.h"

class StrategicButtonName;
extern StrategicButtonName DestroyBuildingButtonName;
extern StrategicButtonName CancelBuildingConstructionButtonName;

struct BuildingConstruction;

struct BuildingQueueEntry
{
	char m_pad0[0x20];
	BuildingConstruction *m_construction;
	char m_pad24[0x10];
	Bool m_paused;
};

class BuildingQueueRules
{
public:
	virtual void slot00();
	virtual void slot04();
	virtual void slot08();
	virtual void slot0C();
	virtual void slot10();
	virtual void slot14();
	virtual void slot18();
	virtual void slot1C();
	virtual Bool canCancel(BuildingQueueEntry *entry);
};

class LivingWorldBuildingLogic
{
public:
	Bool isActive();
	BuildingQueueRules *getRules();
};

extern LivingWorldBuildingLogic *TheLivingWorldBuildingLogic;

class Rva005E1160Flag
{
public:
	virtual ~Rva005E1160Flag();
	void rva005E1160(Bool enabled);

	char m_pad4[0x14];
};

class Rva005E8D71
{
public:
	virtual ~Rva005E8D71();
	virtual void rva005E8CF8();
	virtual void *rva005E8DB5();

	char m_pad4[0x4];
	Rva005E1160Flag m_button;
	BuildingQueueEntry *m_entry;
};

struct BuildingSiteRegion
{
	char m_pad0[0x12C];
	Int m_regionID;
};

struct BuildingSite
{
	char m_pad0[0x18];
	Int m_buildingID;
	BuildingSiteRegion *m_region;
};

struct Rva005E1753Result
{
	Rva005E1753Result(const Rva005E1753Result &other);
	~Rva005E1753Result();

	struct HelpTreeNode *m_node;
};

namespace StrategicHUD
{
class StandardCommandButtonSettings
{
public:
	Rva005E1753Result CreateHelp() const;
};
}

class CommandButtonSettingsSource
{
public:
	virtual ~CommandButtonSettingsSource();
	virtual void slot04();
	virtual const StrategicHUD::StandardCommandButtonSettings *getSettings();

	char m_pad4[0x4];
};

class CommandButtonHelpSource
{
public:
	virtual Rva005E1753Result getResult() = 0;
};

class Rva005E8E80 : public CommandButtonSettingsSource, public CommandButtonHelpSource
{
public:
	virtual Rva005E1753Result getResult();
};

class Rva005E8D38
{
public:
	void rva005E8D38();

	char m_pad0[0x18];
	BuildingSite *m_site;
};
