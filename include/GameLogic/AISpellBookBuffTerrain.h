#pragma once

#include "GameLogic/AISpellBookPower.h"

#include "GameLogic/AISpellBookHeal.h"

class AISpellBookBuffTerrain : public Rva005EE816 {
public:
	virtual ~AISpellBookBuffTerrain();
	virtual Bool shouldActivate(Object *obj);

private:
	AISpellBookBase m_base;
};
