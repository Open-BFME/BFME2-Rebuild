#pragma once

class INI;

class LivingWorldAutoResolveReinforcementSchedule
{
public:
	void initFromINI(INI *ini);
	int m_fields[4];
};

class LivingWorldAutoResolveReinforcementScheduleStoreData
{
public:
	int m_header[3];
	LivingWorldAutoResolveReinforcementSchedule m_schedules[2];
};
