// BuildingBehaviorModuleData.h: the INI data of BuildingBehavior. SIZE 0x38.
// Target facts: ModuleFactory registers the module with operator new 0x38 and
// constructor RVA 0x00456489; buildFieldParse RVA 0x00456206 adds VA 0x00C40748 at +0x0.
// Offsets are the table entries'; each type is what the entry's parse function stores
// (INI::parseReal -> Real, parseDurationUnsignedInt -> UnsignedInt, ...);
// names are the INI tokens. Byte gaps are bytes no table entry writes.
#pragma once
#ifndef BFME2_BUILDING_BEHAVIOR_MODULE_DATA_H
#define BFME2_BUILDING_BEHAVIOR_MODULE_DATA_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/ModuleData.h"
#include "Common/Vector.h"

class INI;
class MultiIniFieldParse;

class BuildingBehaviorModuleData : public ModuleData
{
public:
	BuildingBehaviorModuleData();
	static void buildFieldParse(MultiIniFieldParse &parse);
	static ModuleData *friend_newModuleData(INI *ini);

	_STL::vector<AsciiString> m_windowNames[4];       // +0x8 NightWindowName, FireWindowName, GlowWindowName, FireName
};
// SIZE 0x38
typedef char BuildingBehaviorModuleData_size[(sizeof(BuildingBehaviorModuleData) == 0x38) ? 1 : -1];

#endif
