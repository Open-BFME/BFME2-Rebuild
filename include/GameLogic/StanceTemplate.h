// StanceTemplate.h: the stance templates parsed from Data\INI\Stances.ini and the subsystem that stores them.
// Target facts: the store keeps a std::map (header node at +0x0C) from template key to StanceTemplateData; a
// template is 13 dwords (an unknown leading dword and six 8-byte stance entries).
#pragma once
#ifndef BFME2_STANCETEMPLATE_H
#define BFME2_STANCETEMPLATE_H

#include <map>
#include "Common/GameType.h"
#include "Common/SubsystemInterface.h"

class INI;
class MeleeBehavior;

// One stance of a template: the attribute modifier it applies and its melee behavior.
struct StanceEntry
{
	StanceEntry() : m_attributeModifier(NAMEKEY_INVALID), m_meleeBehavior(0) {}
	NameKeyType m_attributeModifier;
	MeleeBehavior *m_meleeBehavior;
};

enum StanceType
{
	STANCE_UNINITIALIZED,
	STANCE_BATTLE,
	STANCE_AGGRESSIVE,
	STANCE_HOLD_GROUND,
	STANCE_PORCUPINE,
	STANCE_HOLD_GROUND_MOVING,
	STANCE_COUNT
};

// The parsed content of one StanceTemplate.
struct StanceTemplateData
{
	explicit StanceTemplateData(NameKeyType key) : m_key(key) {}

	NameKeyType m_key;
	StanceEntry m_stances[STANCE_COUNT];
};

// The key and data of one StanceTemplate in the store's map.
struct StanceTemplatePair
{
	NameKeyType m_key;
	StanceTemplateData m_data;
};

// The store of the stance templates parsed from Data\INI\Stances.ini.
class StanceTemplateStore : public SubsystemInterface
{
public:
	virtual void init();
	virtual void reset();
	virtual void update();

	StanceTemplateData *findStanceTemplate(NameKeyType key);

	static void parseStanceTemplateDefinition(INI *ini);

private:
	_STL::map<NameKeyType, StanceTemplateData> m_templates;	// +0x0C
};

extern StanceTemplateStore *TheStanceTemplateStore;

#endif
