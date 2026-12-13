// ModelConditionSoundSelectorClientBehaviorModuleData.h: the INI data of ModelConditionSoundSelectorClientBehavior. SIZE 0x14.
// Target facts: ModuleFactory registers the module with operator new 0x14 and
// constructor RVA 0x004CAEE6; buildFieldParse RVA 0x004CB0F3 adds VA 0x00C5F150 at +0x0.
// Offsets are the table entries'; each type is what the entry's parse function stores
// (INI::parseReal -> Real, parseDurationUnsignedInt -> UnsignedInt, ...);
// names are the INI tokens. Byte gaps are bytes no table entry writes.
#pragma once
#ifndef BFME2_MODEL_CONDITION_SOUND_SELECTOR_CLIENT_BEHAVIOR_MODULE_DATA_H
#define BFME2_MODEL_CONDITION_SOUND_SELECTOR_CLIENT_BEHAVIOR_MODULE_DATA_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/ModuleData.h"
#include "Common/ModelConditionFlags.h"
#include "Common/Rva002390CB.h"
#include <set>
#include <vector>

class INI;
class MultiIniFieldParse;

class BfmeOwnedRecordArray56
{
public:
	BfmeOwnedRecordArray56(const BfmeOwnedRecordArray56 &other);
	Rva002390CB m_records[56];
};

struct BfmeStringRecord002CF550
{
	~BfmeStringRecord002CF550();
	AsciiString m_text;
	Rva002390CB m_sound;
};

typedef _STL::_Rb_tree<BfmeStringRecord002CF550, BfmeStringRecord002CF550,
	_STL::_Identity<BfmeStringRecord002CF550>, _STL::less<BfmeStringRecord002CF550>,
	_STL::allocator<BfmeStringRecord002CF550> > ModelConditionSoundTree;

extern template ModelConditionSoundTree::_Rb_tree(const ModelConditionSoundTree &);
extern template ModelConditionSoundTree::~_Rb_tree();

// One sound state owns a condition set, indexed sound records and named sounds.
struct BfmeObject544
{
	BfmeObject544();
	BfmeObject544(const BfmeObject544 &);
	~BfmeObject544();

	ModelConditionFlags m_conditions;
	BfmeOwnedRecordArray56 m_sounds;
	ModelConditionSoundTree m_extraSounds;
	UnsignedInt m_unk0x218;
	Bool m_unk0x21c;
	UnsignedByte m_pad0x21d[3];
};
// SIZE 0x220
typedef char BfmeObject544_size[(sizeof(BfmeObject544) == 0x220) ? 1 : -1];

class ModelConditionSoundSelectorClientBehaviorModuleData : public ModuleData
{
public:
	ModelConditionSoundSelectorClientBehaviorModuleData();
	static void buildFieldParse(MultiIniFieldParse &parse);
	static ModuleData *friend_newModuleData(INI *ini);

	_STL::vector<BfmeObject544> m_soundStates;	// +0x8 SoundState; unresolved: Rva004CB047Parse
};
// SIZE 0x14
typedef char ModelConditionSoundSelectorClientBehaviorModuleData_size[(sizeof(ModelConditionSoundSelectorClientBehaviorModuleData) == 0x14) ? 1 : -1];

#endif
