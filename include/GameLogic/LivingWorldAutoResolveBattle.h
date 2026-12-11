#pragma once

#include "Common/GameType.h"
#include <map>
#include <vector>

class LivingWorldAutoResolveUnit;

// Visitor invoked once per unit; returning false stops the enumeration.
struct Pred004F6234
{
	virtual Bool operator()(LivingWorldAutoResolveUnit *unit) = 0;
};

// Visitor invoked once per reinforcement unit; returning false stops the enumeration.
class Rva004F76EAPred
{
public:
	virtual Bool operator()(LivingWorldAutoResolveUnit *unit) = 0;
};

// Units that join the battle in one round.
struct Rva004FA168Storage
{
	std::vector<LivingWorldAutoResolveUnit *> m_units;
};

// Per-side unit lists addressed one slot past the owner's leading list.
class Rva004F621F
{
public:
	Int rva004F621F(Int side) const;

	std::vector<LivingWorldAutoResolveUnit *> m_unitLists[3];
};

class LivingWorldAutoResolveBattle
{
public:
	enum { SIDE_COUNT = 2 };

	typedef std::map<Int, Rva004FA168Storage> ReinforcementMap;

	void determineWinner();

	void enumerateCurrentUnits(Int side, Pred004F6234 *visitor);
	void enumerateReinforcementUnits(Int side, Int round, Rva004F76EAPred *visitor);

	Int m_unknown0;
	Int m_unknown4;
	Int m_unknown8;
	std::vector<LivingWorldAutoResolveUnit *> m_currentUnits[SIDE_COUNT];
	ReinforcementMap m_reinforcements[SIDE_COUNT];
	UnsignedByte m_unresolvedResults[60];
	Int m_winner;
	Int m_roundNumber;
};
