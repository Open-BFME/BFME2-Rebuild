// BroadcastStealthUpdateModuleData.h: the broadcast stealth update's INI data.
// Target facts: SIZE 0x144 (ModuleFactory operator new). The field table (VA 0x00C522C0) adds AllowKindOf at +0x8,
// Radius at +0x24, DelayBetweenUpdates at +0x28 and PersistantConditions at +0x140; buildFieldParse
// (RVA 0x004A33BE) adds the table at +0x0 and UpgradeMuxData at +0x30. The constructor (RVA 0x002553F6)
// clears the pointer at +0x2C, which no table entry writes.
#pragma once
#ifndef BFME2_BROADCAST_STEALTH_UPDATE_MODULE_DATA_H
#define BFME2_BROADCAST_STEALTH_UPDATE_MODULE_DATA_H

#include "Common/GameType.h"
#include <stddef.h>
#include "GameLogic/Module/ModuleData.h"
#include "GameLogic/Module/UpgradeMuxData.h"
#include "Common/BitFlags.h"

class INI;
class MultiIniFieldParse;

// What the pointer at +0x2C reaches: the constructor reads the 16-bit count at +0x4.
struct BroadcastStealthUpdateWakeInfo
{
	UnsignedInt m_unk0x0;
	UnsignedShort m_count;                                 // +0x4
};

class BroadcastStealthUpdateModuleData : public ModuleData
{
public:
	BroadcastStealthUpdateModuleData() throw();
	static void buildFieldParse(MultiIniFieldParse &parse);

	KindOfMaskType m_allowKindOf;                          // +0x8 AllowKindOf; BitFlags<218>
	Real m_radius;                                         // +0x24 Radius
	UnsignedInt m_delayBetweenUpdates;                     // +0x28 DelayBetweenUpdates; duration, frames
	const BroadcastStealthUpdateWakeInfo *m_wakeInfo;      // +0x2C; the constructor clears it, no table entry writes it
	UpgradeMuxData m_upgradeMuxData;                       // +0x30; added by buildFieldParse at +0x30
	UnsignedInt m_persistentConditions;                    // +0x140 PersistantConditions
};
// SIZE 0x144
typedef char BroadcastStealthUpdateModuleData_size[(sizeof(BroadcastStealthUpdateModuleData) == 0x144) ? 1 : -1];
typedef char BroadcastStealthUpdateModuleData_off_m_allowKindOf[(offsetof(BroadcastStealthUpdateModuleData, m_allowKindOf) == 0x8) ? 1 : -1];
typedef char BroadcastStealthUpdateModuleData_off_m_radius[(offsetof(BroadcastStealthUpdateModuleData, m_radius) == 0x24) ? 1 : -1];
typedef char BroadcastStealthUpdateModuleData_off_m_upgradeMuxData[(offsetof(BroadcastStealthUpdateModuleData, m_upgradeMuxData) == 0x30) ? 1 : -1];
typedef char BroadcastStealthUpdateModuleData_off_m_persistentConditions[(offsetof(BroadcastStealthUpdateModuleData, m_persistentConditions) == 0x140) ? 1 : -1];

#endif
