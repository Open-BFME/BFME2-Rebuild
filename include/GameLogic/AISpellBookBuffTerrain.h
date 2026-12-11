#pragma once

#include "GameLogic/AISpellBookHeal.h"

class AISpellBookBuffTerrain {
public:
	virtual ~AISpellBookBuffTerrain();
	virtual Bool shouldActivate(Object *obj);
	Bool checkTargetPosition(const Coord3D *pos, Object *obj);

private:
	char m_pad[0x24];
	AISpellBookBase m_base;
};
