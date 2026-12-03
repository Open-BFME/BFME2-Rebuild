#pragma once

#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include <map>

class INI;

enum
{
	AUTO_RESOLVE_UNIT_TYPE_COUNT = 8
};

enum AutoResolveAttackState
{
	AUTO_RESOLVE_ATTACK_NO,
	AUTO_RESOLVE_ATTACK_YES,
	AUTO_RESOLVE_ATTACK_UNKNOWN
};

// Living World auto-resolve weapon: per-unit-type damage, level bonuses and
// a lazily evaluated flag telling whether the weapon can attack at all.
class LivingWorldAutoResolveWeaponTemplate
{
public:
	static void parseDamagePerRoundIntoTable(INI *ini, void *instance, void *store, const void *userData);

	void evaluateCanAttack();
	Bool canAttack();
	Real getDamage(Int level, Real health, Real maxHealth, Int unitType);

	AsciiString m_name;
	std::map<Int, Real> m_levelBonus;
	Int m_missPercentChance;
	Real m_damagePerRound[AUTO_RESOLVE_UNIT_TYPE_COUNT];
	Bool m_reduceAttackWhenHurt;
	AutoResolveAttackState m_canAttack;
};
