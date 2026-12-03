// Award system INI records: the triggers and thing statistics read by the
// AwardSystemManager parsers.
#pragma once
#ifndef BFME2_AWARDSYSTEM_H
#define BFME2_AWARDSYSTEM_H

#include "Common/GameType.h"
#include <vector>

// One award trigger: the statistics it watches and the value they must reach.
class AwardTrigger
{
public:
	NameKeyType getStatNameKey(Int index) const;

	std::vector<NameKeyType> m_statNames;
	Int m_threshold;
};

// A statistic counted over two lists of thing templates.
class ThingStat
{
public:
	Int getSecondaryThingCount() const;
	NameKeyType getThingName(Int index) const;
	NameKeyType getSecondaryThingName(Int index) const;

	NameKeyType m_name;
	std::vector<NameKeyType> m_thingNames;
	std::vector<NameKeyType> m_secondaryThingNames;
};

#endif
