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
#include <vector>

class INI;
class MultiIniFieldParse;

// One SoundState entry. SIZE 0x220: copy 0x004CAD61, default 0x004CAD17, destructor 0x004CACB8.
// Byte storage is left unresolved past the condition set: an array of eight 0x38-byte records at +0x4C,
// a 0xC-byte container at +0x20C, a value at +0x218 and a flag at +0x21C (what Rva004CABE5Store::find reads).
struct BfmeObject544
{
	BfmeObject544();
	BfmeObject544(const BfmeObject544 &);
	~BfmeObject544();

	ModelConditionFlags m_conditions;
	UnsignedByte m_unk0x4c[0x1C0];
	UnsignedByte m_unk0x20c[0xC];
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
