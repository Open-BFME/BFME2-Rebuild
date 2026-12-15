// LargeGroupAudioAudioMap: one LargeGroupAudioMap INI block. SIZE 0xF8.
// Overridable (0x10) is the base; the table 0x00C3613C holds only the deleting
// destructor. The field table names the INI-parsed members: Size +0x10,
// Sound +0x1C, StartThreshold +0xE0, StopThreshold +0xE2, HandOffModeDuration
// +0xE4, MaximumAudioSpeed +0x14, Required/ExcludedModelConditionFlags +0x28 and
// +0x74, Required/ExcludedObjectStatusBits +0xC0 and +0xD0, IgnoreStealthedUnits +0xE5.
#pragma once
#ifndef BFME2_LARGE_GROUP_AUDIO_AUDIO_MAP_H
#define BFME2_LARGE_GROUP_AUDIO_AUDIO_MAP_H

#include <stddef.h>
#include <vector>
#include "Common/GameType.h"
#include "Common/Overridable.h"
#include "Common/AsciiString.h"
#include "Common/BitFlags.h"
#include "Common/ModelConditionFlags.h"

class LargeGroupAudioSoundKeyPair;

class LargeGroupAudioAudioMap : public Overridable
{
public:
	LargeGroupAudioAudioMap(AsciiString name);
	virtual ~LargeGroupAudioAudioMap();
	void rva003EDC16();										// 0x003EDC16: walks m_soundKeyPairs

public:
	Real m_size;											// +0x10 Size
	Real m_maximumAudioSpeed;								// +0x14 MaximumAudioSpeed, per logic frame
	AsciiString m_name;										// +0x18
	std::vector<LargeGroupAudioSoundKeyPair *> m_soundKeyPairs;	// +0x1C Sound blocks, owned
	ModelConditionFlags m_requiredModelConditionFlags;		// +0x28
	ModelConditionFlags m_excludedModelConditionFlags;		// +0x74
	ObjectStatusMaskType m_requiredObjectStatusBits;		// +0xC0
	ObjectStatusMaskType m_excludedObjectStatusBits;		// +0xD0
	UnsignedShort m_startThreshold;								// +0xE0
	UnsignedShort m_stopThreshold;								// +0xE2
	UnsignedByte m_handOffModeDuration;						// +0xE4
	Bool m_ignoreStealthedUnits;							// +0xE5
	Real m_unk0xE8;											// +0xE8 -1 until set at run time
	Real m_unk0xEC;											// +0xEC
	Real m_unk0xF0;											// +0xF0
	Real m_unk0xF4;											// +0xF4
};
// SIZE 0xF8
typedef char LargeGroupAudioAudioMapSize[(sizeof(LargeGroupAudioAudioMap) == 0xF8) ? 1 : -1];
typedef char LargeGroupAudioAudioMapNameOffset[(offsetof(LargeGroupAudioAudioMap, m_name) == 0x18) ? 1 : -1];
typedef char LargeGroupAudioAudioMapStartThresholdOffset[(offsetof(LargeGroupAudioAudioMap, m_startThreshold) == 0xE0) ? 1 : -1];

#endif
