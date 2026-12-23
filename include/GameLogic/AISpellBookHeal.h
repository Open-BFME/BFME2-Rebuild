#pragma once

#include "GameLogic/AISpellBookPower.h"
#include "GameLogic/SkirmishAI/AISpellBookCombatStats.h"

#include "Common/GameType.h"

class Coord3D;
class Object;
class Player;

class AISpellBookBase {
public:
	Object *findUnitInCombat(Player *player, Bool ownUnits, Bool needsHealing);
	Bool findDenseStructureCenter(Player *player, Player *viewer, Coord3D *center);
	void getStatsInCombatRange(Rva005EE9CE *stats, Object *unit, Real range);
};

class AISpellBookHeal : public Rva005EE816 {
public:
	virtual ~AISpellBookHeal();
	virtual Bool shouldActivate(Object *obj);

private:
	AISpellBookBase m_base;
};
