#pragma once

#include "Common/AsciiString.h"
#include "Common/GameType.h"
#include "Common/STLTypedefs.h"
#include <hash_map>
#include <set>

class INI;

// One row of a battle bonus table: the multipliers granted once the bonus
// count reaches MinCount.
struct LivingWorldAutoResolveBattleBonusRow
{
	Int m_minCount;
	Real m_weaponMultiplier;
	Real m_armorMultiplier;
	Real m_experienceMultiplier;
};

// Rows sort by descending MinCount, so lower_bound finds the best row a
// count qualifies for.
struct LivingWorldAutoResolveBattleBonusRowGreater
{
	Bool operator()(const LivingWorldAutoResolveBattleBonusRow &a, const LivingWorldAutoResolveBattleBonusRow &b) const
	{
		return a.m_minCount > b.m_minCount;
	}
};

class LivingWorldAutoResolveBattleBonusTable
{
public:
	typedef _STL::set<LivingWorldAutoResolveBattleBonusRow, LivingWorldAutoResolveBattleBonusRowGreater> RowSet;

	static void iniAppendBonusToTable(INI *ini, void *instance, void *store, const void *userData);

	RowSet m_rows;
};

// A named bonus source: its table and how many times it applies.
struct LivingWorldAutoResolveBattleBonusEntry
{
	const LivingWorldAutoResolveBattleBonusTable *m_table;
	Int m_count;
};

class LivingWorldAutoResolveBattleBonus
{
public:
	typedef _STL::hash_map<AsciiString, LivingWorldAutoResolveBattleBonusEntry, rts::hash<AsciiString>, _STL::equal_to<AsciiString> > EntryMap;

	void reset();

	void GetFinalBonuses(Real *weaponBonus, Real *armorBonus, Real *experienceBonus);

	Int m_unknown0;
	Int m_unknown4;
	EntryMap m_entries;
	Int m_unknown1C;
	Real m_weaponMultiplier;
	Real m_armorMultiplier;
	Real m_experienceMultiplier;
};
