// UpgradeSoundSelectorClientBehaviorModuleData.h: the INI data of UpgradeSoundSelectorClientBehavior. SIZE 0x14.
// Target facts: ModuleFactory registers the module with operator new 0x14 and
// constructor RVA 0x004CB9F3; buildFieldParse RVA 0x004CBBB4 adds VA 0x00C5F2DC at +0x0.
// Offsets are the table entries'; each type is what the entry's parse function stores
// (INI::parseReal -> Real, parseDurationUnsignedInt -> UnsignedInt, ...);
// names are the INI tokens. Byte gaps are bytes no table entry writes.
#pragma once
#ifndef BFME2_UPGRADE_SOUND_SELECTOR_CLIENT_BEHAVIOR_MODULE_DATA_H
#define BFME2_UPGRADE_SOUND_SELECTOR_CLIENT_BEHAVIOR_MODULE_DATA_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/ModuleData.h"
#include "GameLogic/Module/ModelConditionSoundSelectorClientBehaviorModuleData.h"
#include "Common/UpgradeMaskType.h"
#include <vector>

class INI;
class MultiIniFieldParse;

// Each entry owns upgrade masks, condition filters and indexed and named sounds.
struct BfmeRecordOwner900
{
	BfmeRecordOwner900();
	BfmeRecordOwner900(const BfmeRecordOwner900 &other);
	~BfmeRecordOwner900();

	UpgradeMaskType m_activationMask;
	UpgradeMaskType m_conflictingMask;
	_STL::vector<AsciiString> m_activationUpgradeNames;
	_STL::vector<AsciiString> m_conflictingUpgradeNames;
	ModelConditionFlags m_requiredConditions;
	ModelConditionFlags m_excludedConditions;
	BfmeOwnedRecordArray56 m_sounds;
	ModelConditionSoundTree m_extraSounds;
	UnsignedInt m_voicePriority;
	Bool m_hasVoicePriority;
	Bool m_hasRequiredConditions;
	Bool m_hasExcludedConditions;
};
typedef char BfmeRecordOwner900_size[(sizeof(BfmeRecordOwner900) == 900) ? 1 : -1];

extern template _STL::vector<AsciiString>::~vector();

class UpgradeSoundSelectorClientBehaviorModuleData : public ModuleData
{
public:
	UpgradeSoundSelectorClientBehaviorModuleData();
	static void buildFieldParse(MultiIniFieldParse &parse);
	static ModuleData *friend_newModuleData(INI *ini);
	static void parseSoundUpgrade(INI *ini, void *instance, void *store, const void *userData);
	static void parseVoicePriority(INI *ini, void *instance, void *store, const void *userData);

	UnsignedByte m_unk0x8[0xC];
};
// SIZE 0x14
typedef char UpgradeSoundSelectorClientBehaviorModuleData_size[(sizeof(UpgradeSoundSelectorClientBehaviorModuleData) == 0x14) ? 1 : -1];

#endif
