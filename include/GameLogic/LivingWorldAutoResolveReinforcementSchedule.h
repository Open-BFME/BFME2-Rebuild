#pragma once

#include <map>

class INI;

class LivingWorldAutoResolveReinforcementSchedule
{
public:
	void initFromINI(INI *ini);
	int getRoundForArmyNumber(int armyNumber);
	_STL::map<int, int> m_rounds;
	int m_armyNumberStride;
};

class LivingWorldAutoResolveReinforcementScheduleStoreData
{
public:
	int m_header[3];
	LivingWorldAutoResolveReinforcementSchedule m_schedules[2];
};
