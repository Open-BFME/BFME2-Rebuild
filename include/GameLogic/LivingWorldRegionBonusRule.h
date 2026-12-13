// LivingWorldRegionBonusRule.h: a region bonus rule read from the campaign INI. Each parsed rule takes the next
// id from a class-wide counter (ParseINI 0x00210AB8 and getNextRuleID 0x0020E4BC both touch it).
// Only the members a recovered row uses are declared.
#pragma once
#ifndef BFME2_LIVINGWORLDREGIONBONUSRULE_H
#define BFME2_LIVINGWORLDREGIONBONUSRULE_H
#include "Common/GameType.h"
class LivingWorldRegionBonusRule
{
private:
	static Int getNextRuleID();
	static Int s_ruleCount;
};
#endif
