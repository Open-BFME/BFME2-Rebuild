// RandomSoundSelectorClientBehaviorModuleData.h: the INI data of RandomSoundSelectorClientBehavior. SIZE 0x1E0.
// ModuleFactory registers the module with operator new 0x1E0. The constructor builds two members
// (at +0x8 and +0x1C8) whose types are not established yet; they are kept as bytes here.
// Names are the INI tokens.
#pragma once
#ifndef BFME2_RANDOM_SOUND_SELECTOR_CLIENT_BEHAVIOR_MODULE_DATA_H
#define BFME2_RANDOM_SOUND_SELECTOR_CLIENT_BEHAVIOR_MODULE_DATA_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/ModuleData.h"

class INI;
class MultiIniFieldParse;

class RandomSoundSelectorClientBehaviorModuleData : public ModuleData
{
public:
	RandomSoundSelectorClientBehaviorModuleData();
	static void buildFieldParse(MultiIniFieldParse &parse);
	static ModuleData *friend_newModuleData(INI *ini);
	static void parseVoicePriority(INI *ini, void *instance, void *store, const void *userData);

	UnsignedByte m_unk0x8[0x1CC];
	Real m_chance;					// Chance; the constructor sets 1.0
	UnsignedInt m_voicePriority;	// VoicePriority
	Bool m_unk0x1DC;				// returned with the selected value; the constructor clears it
	Bool m_rerollOnEveryFrame;		// RerollOnEveryFrame; the constructor sets it
	UnsignedByte m_pad0x1DE[2];
};
// SIZE 0x1E0
typedef char RandomSoundSelectorClientBehaviorModuleData_size[(sizeof(RandomSoundSelectorClientBehaviorModuleData) == 0x1E0) ? 1 : -1];

#endif
