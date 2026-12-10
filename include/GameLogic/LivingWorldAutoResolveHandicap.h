#pragma once

#include <map>

#include "Common/GameType.h"
#include "Common/SubsystemInterface.h"

class INI;

// One AutoResolveHandicapLevel INI block. The native field table names the
// level at +0 and the weapon, armor and experience multipliers at +4, +8 and +C.
class LivingWorldAutoResolveHandicap
{
public:
	LivingWorldAutoResolveHandicap()
		: m_guiDisplayedLevel(0), m_weaponMultiplier(1.0f), m_armorMultiplier(1.0f),
		  m_experienceMultiplier(1.0f) {}

	void parseBlockFromINI(INI *ini);

	Int m_guiDisplayedLevel;
	Real m_weaponMultiplier;
	Real m_armorMultiplier;
	Real m_experienceMultiplier;
};

// The handicap levels, keyed by their displayed level.
class LivingWorldAutoResolveHandicapStore : public SubsystemInterface
{
public:
	virtual void init();
	virtual void reset();
	virtual void update();

	// Returns the first entry at or above the level, else the highest one.
	LivingWorldAutoResolveHandicap *getHandicapForLevel(Int level);

	typedef _STL::map<Int, LivingWorldAutoResolveHandicap> HandicapMap;

	HandicapMap m_handicaps;
};

extern LivingWorldAutoResolveHandicapStore *TheLivingWorldAutoResolveHandicapStore;
