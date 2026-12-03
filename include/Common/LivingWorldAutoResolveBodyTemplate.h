#pragma once

#include <map>
#include "Common/GameType.h"

class LivingWorldAutoResolveBodyTemplate {
public:
	Real getHitpointsForLevel(Int level);
	Real getRegenRateForLevel(Int level);

private:
	_STL::map<Int, Real> m_hitpointsByLevel;
	_STL::map<Int, Real> m_regenRateByLevel;
};
