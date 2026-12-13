#pragma once
#include <stddef.h>

struct LivingWorldGroupOwner;

struct LivingWorldArmyEntry
{
	char m_unknown[0x38];
	LivingWorldGroupOwner *m_owner;
};

struct LivingWorldUnitEntry
{
	char m_unknown[0x38];
	LivingWorldGroupOwner *m_owner;
};

struct LivingWorldStructureEntry
{
	char m_unknown[0x38];
	LivingWorldGroupOwner *m_owner;
};

LivingWorldArmyEntry *findLivingWorldArmyEntry(int id);
LivingWorldUnitEntry *findLivingWorldUnitEntry(int id);
LivingWorldStructureEntry *findLivingWorldStructureEntry(int id);

class LivingWorldEntryFilter
{
public:
	virtual ~LivingWorldEntryFilter();
	virtual bool acceptStructure(LivingWorldStructureEntry *entry) = 0;
	virtual bool acceptUnit(LivingWorldUnitEntry *entry) = 0;
	virtual bool acceptArmy(LivingWorldArmyEntry *entry) = 0;
	virtual bool acceptStructureOwner(LivingWorldGroupOwner *owner) = 0;
	virtual bool acceptUnitOwner(LivingWorldGroupOwner *owner) = 0;
	virtual bool acceptArmyOwner(LivingWorldGroupOwner *owner) = 0;
};

class LivingWorldEntryClassifier
{
public:
	enum Result
	{
		ARMY_OWNER,
		ARMY,
		UNIT_OWNER,
		UNIT,
		STRUCTURE_OWNER,
		STRUCTURE,
		NONE
	};

	int classify(int id);

private:
	LivingWorldEntryFilter *m_filter;
	bool m_checkArmies;
	bool m_checkUnits;
	bool m_checkStructures;
};
