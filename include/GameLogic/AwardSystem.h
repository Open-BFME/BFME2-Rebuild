// Award system INI records: the triggers and thing statistics read by the
// AwardSystemManager parsers.
#pragma once
#ifndef BFME2_AWARDSYSTEM_H
#define BFME2_AWARDSYSTEM_H

#include "Common/GameType.h"
#include <vector>
#include "Common/AsciiString.h"
#include "Common/BitFlags.h"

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
	KindOfMaskType m_kindOf;
	KindOfMaskType m_excludedKindOf;
	AsciiString m_nameTag;
	AsciiString m_descriptionTag;
	AsciiString m_primaryKey;
	AsciiString m_secondaryKey;
	Bool m_multiPlayerOnly;
};

class ObjectAward
{
public:
	NameKeyType m_name;
	std::vector<NameKeyType> m_upgradeAwards;
	AsciiString m_nameTag;
	AsciiString m_descriptionTag;
	AsciiString m_imageName;
	std::vector<AwardTrigger> m_triggers;
};

#endif
