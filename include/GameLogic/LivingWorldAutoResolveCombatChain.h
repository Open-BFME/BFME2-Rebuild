#pragma once
#ifndef BFME2_LIVINGWORLDAUTORESOLVECOMBATCHAIN_H
#define BFME2_LIVINGWORLDAUTORESOLVECOMBATCHAIN_H

#include "Common/GameType.h"
#include "Common/BitFlags.h"
#include <set>

class INI;

enum { AUTO_RESOLVE_UNIT_TYPE_COUNT = 8 };

// One Target entry of a combat chain: an auto-resolve unit type and its attack priority.
struct AutoResolveCombatTarget
{
	Int unitType;
	Int priority;
};

// Orders targets by priority, then by unit type.
struct AutoResolveCombatTargetLess
{
	Bool operator()(const AutoResolveCombatTarget &a, const AutoResolveCombatTarget &b) const;
};

// The set's node layout (value after the four-word node header) and the
// bit mask of unit types without an explicit priority follow the retail accessors.
class LivingWorldAutoResolveCombatChain
{
public:
	typedef std::set<AutoResolveCombatTarget, AutoResolveCombatTargetLess> TargetSet;

	Bool getHighestPriorityTarget(AutoResolveCombatTarget *out);
	Bool getNextHighestPriorityTarget(AutoResolveCombatTarget *out, const AutoResolveCombatTarget &current);

private:
	friend void parseAutoResolveCombatChainTarget(INI *ini, LivingWorldAutoResolveCombatChain *instance, LivingWorldAutoResolveCombatChain *chain, const LivingWorldAutoResolveCombatChain *userData);

	Int m_unknown;
	TargetSet m_targets;
	BitFlags<AUTO_RESOLVE_UNIT_TYPE_COUNT> m_unprioritizedTypes;
};

#endif
