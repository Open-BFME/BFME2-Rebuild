// PlayerUpgradeSpecialPowerModuleData.h: the INI data of PlayerUpgradeSpecialPower. SIZE 0x88.
// Target facts: ModuleFactory registers the module with operator new 0x88 and
// constructor RVA 0x004C7D68; buildFieldParse RVA 0x004C7E48 calls SpecialPowerModuleData::buildFieldParse, then adds VA 0x00C5E23C at +0x0.
// Offsets are the table entries'; each type is what the entry's parse function stores
// (INI::parseReal -> Real, parseDurationUnsignedInt -> UnsignedInt, ...);
// names are the INI tokens. Byte gaps are bytes no table entry writes.
// m_upgradeName +0x7C is a vector<AsciiString> (the constructor builds a _Vector_base 0x00211E58 and clears it through
// vector<AsciiString>::erase 0x0002CCFC; the entry's parse function is Rva004C7E09_ParseUpgradeName 0x004C7E09).
#pragma once
#ifndef BFME2_PLAYER_UPGRADE_SPECIAL_POWER_MODULE_DATA_H
#define BFME2_PLAYER_UPGRADE_SPECIAL_POWER_MODULE_DATA_H

#include <stddef.h>
#include <vector>
#include "Common/AsciiString.h"
#include "Common/GameType.h"
#include "GameLogic/Module/SpecialPowerModuleData.h"

class INI;
class MultiIniFieldParse;

extern template _STL::vector<AsciiString>::vector(const _STL::vector<AsciiString> &);
extern template _STL::vector<AsciiString>::~vector();

// Base SpecialPowerModuleData: the constructor calls its constructor on this. It ends at 0x7C (its own operator-new size);
// this class's members follow it.
typedef char PlayerUpgradeSpecialPowerModuleData_base_size[(sizeof(SpecialPowerModuleData) == 0x7C) ? 1 : -1];

class PlayerUpgradeSpecialPowerModuleData : public SpecialPowerModuleData
{
public:
	PlayerUpgradeSpecialPowerModuleData();
	virtual ~PlayerUpgradeSpecialPowerModuleData();
	static void buildFieldParse(MultiIniFieldParse &parse);
	static ModuleData *friend_newModuleData(INI *ini);

	_STL::vector<AsciiString> m_upgradeName;                // +0x7C UpgradeName
};
// SIZE 0x88
typedef char PlayerUpgradeSpecialPowerModuleData_size[(sizeof(PlayerUpgradeSpecialPowerModuleData) == 0x88) ? 1 : -1];
typedef char PlayerUpgradeSpecialPowerModuleData_off_m_upgradeName[(offsetof(PlayerUpgradeSpecialPowerModuleData, m_upgradeName) == 0x7C) ? 1 : -1];

#endif
