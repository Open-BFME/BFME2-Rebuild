#pragma once
#ifndef BFME2_SPECIAL_POWER_TIMER_REFRESH_SPECIAL_POWER_H
#define BFME2_SPECIAL_POWER_TIMER_REFRESH_SPECIAL_POWER_H

#include "GameLogic/Module/SpecialPowerModule.h"

class SpecialPowerTimerRefreshSpecialPower : public SpecialPowerModule
{
public:
	SpecialPowerTimerRefreshSpecialPower(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
};

#endif
