// FoundationAIUpdateModuleData.h: INI data of the FoundationAIUpdate module. SIZE 0x10 (ModuleFactory operator new).
#pragma once
#ifndef BFME2_FOUNDATIONAIUPDATEMODULEDATA_H
#define BFME2_FOUNDATIONAIUPDATEMODULEDATA_H

#include "Common/GameType.h"
#include "GameLogic/Module/ModuleData.h"

class FoundationAIUpdateModuleData : public ModuleData
{
public:
	Real m_8;										// 0x08
	Int m_C;										// 0x0C
};
// SIZE 0x10
typedef char FoundationAIUpdateModuleData_size[(sizeof(FoundationAIUpdateModuleData) == 0x10) ? 1 : -1];

#endif
