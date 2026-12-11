#pragma once

#include "Common/GameType.h"

class Coord3D;
class Object;
class Player;

// Totals gathered over the units fighting around a target.
struct CombatRangeStats {
	CombatRangeStats();
	Int m_unitCount;
	Real m_healthRatio;
	Int m_enemyCount;
	Real m_enemyHealthRatio;
};

class AISpellBookBase {
public:
	Object *findUnitInCombat(Player *player, Bool ownUnits, Bool needsHealing);
	Bool findDenseStructureCenter(Player *player, Player *viewer, Coord3D *center);
	void getStatsInCombatRange(CombatRangeStats *stats, Object *unit, Real range);
};

class AISpellBookHeal {
public:
	virtual ~AISpellBookHeal();
	virtual Bool shouldActivate(Object *obj);
	Bool checkTargetPosition(const Coord3D *pos, Object *obj);

private:
	char m_pad[0x24];
	AISpellBookBase m_base;
};
