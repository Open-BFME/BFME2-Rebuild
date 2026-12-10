// BroadcastStealthUpdateModuleData.h: the broadcast stealth update's INI data.
// Target facts: SIZE 0x144 (ModuleFactory operator new); its fields are not yet recovered.
#pragma once
#ifndef BFME2_BROADCAST_STEALTH_UPDATE_MODULE_DATA_H
#define BFME2_BROADCAST_STEALTH_UPDATE_MODULE_DATA_H

#include "Common/GameType.h"
#include "GameLogic/Module/ModuleData.h"

class INI;
class MultiIniFieldParse;

class BroadcastStealthUpdateModuleData : public ModuleData
{
public:
	BroadcastStealthUpdateModuleData() throw();
	static void buildFieldParse(MultiIniFieldParse &parse);

	UnsignedByte m_fields[0x144 - sizeof(ModuleData)];
};

#endif
