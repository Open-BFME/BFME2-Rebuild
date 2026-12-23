// PartTheHeavensUpdateModuleData.h: the INI data of PartTheHeavensUpdate. SIZE 0x94.
// Target facts: ModuleFactory registers the module with operator new 0x94 and
// constructor RVA 0x004ACBF8; buildFieldParse RVA 0x004AC987 adds VA 0x00C54DD8 at +0x0.
// Offsets are the table entries'; each type is what the entry's parse function stores
// (INI::parseReal -> Real, parseDurationUnsignedInt -> UnsignedInt, ...);
// names are the INI tokens. Byte gaps are bytes no table entry writes.
// Unresolved (byte storage up to the next member, named after the token):
// The constructor builds each curve and gives it one key; the curve class name is the ledger's.
#pragma once
#ifndef BFME2_PART_THE_HEAVENS_UPDATE_MODULE_DATA_H
#define BFME2_PART_THE_HEAVENS_UPDATE_MODULE_DATA_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/ModuleData.h"
#include "Common/AsciiString.h"
#include "Common/FunctionCurve.h"
#include "Common/GameMemory.h"

class INI;
class MultiIniFieldParse;

class Rva002BF807 : public Rva00504EADCurve
{
public:
	Rva002BF807() throw();
	~Rva002BF807() { if (m_keys.m_begin) freeBlock(m_keys.m_begin); }
};

class PartTheHeavensUpdateModuleData : public ModuleData
{
public:
	PartTheHeavensUpdateModuleData();
	static void buildFieldParse(MultiIniFieldParse &parse);
	static ModuleData *friend_newModuleData(INI *ini);

	AsciiString m_texture;                                 // +0x8 Texture
	Int m_color;                                           // +0xC Color
	Rva002BF807 m_radius;                                  // +0x10 Radius
	Rva002BF807 m_opacity;                                 // +0x3C Opacity
	Rva002BF807 m_angle;                                   // +0x68 Angle
};
// SIZE 0x94
typedef char PartTheHeavensUpdateModuleData_size[(sizeof(PartTheHeavensUpdateModuleData) == 0x94) ? 1 : -1];
typedef char PartTheHeavensUpdateModuleData_off_m_texture[(offsetof(PartTheHeavensUpdateModuleData, m_texture) == 0x8) ? 1 : -1];
typedef char PartTheHeavensUpdateModuleData_off_m_color[(offsetof(PartTheHeavensUpdateModuleData, m_color) == 0xC) ? 1 : -1];
typedef char PartTheHeavensUpdateModuleData_off_m_radius[(offsetof(PartTheHeavensUpdateModuleData, m_radius) == 0x10) ? 1 : -1];
typedef char PartTheHeavensUpdateModuleData_off_m_opacity[(offsetof(PartTheHeavensUpdateModuleData, m_opacity) == 0x3C) ? 1 : -1];
typedef char PartTheHeavensUpdateModuleData_off_m_angle[(offsetof(PartTheHeavensUpdateModuleData, m_angle) == 0x68) ? 1 : -1];

#endif
