// W3DHordeModelDrawModuleData.h: the horde model draw's module data, only the LodOptions part.
// Target facts: buildFieldParse 0x000793E5 registers one field, LodOptions (parser 0x00079305),
// which picks Low, Medium or High and parses that block into the 0x14-byte entry at
// +0x188 + level * 0x14 with the table at VA 0x00BC6B00 (the offsets below).
// The getters index the entries with GetLODIndex 0x0007912D.
#pragma once
#ifndef BFME2_W3DHORDEMODELDRAWMODULEDATA_H
#define BFME2_W3DHORDEMODELDRAWMODULEDATA_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/W3DModelDrawModuleData.h"

class INI;
class MultiIniFieldParse;

struct HordeModelLodOptions
{
	Bool m_allowMultipleModels;			// +0x00 AllowMultipleModels
	Int m_maxRandomTextures;			// +0x04 MaxRandomTextures
	Int m_maxRandomAnimations;			// +0x08 MaxRandomAnimations
	Real m_maxAnimFrameDelta;			// +0x0C MaxAnimFrameDelta
	Int m_randomStartFramePercent;		// +0x10 RandomStartFramePercent
};

class W3DHordeModelDrawModuleData : public W3DModelDrawModuleData
{
public:
	W3DHordeModelDrawModuleData();			// 0x000789E3
	static ModuleData *friend_newModuleData(INI *ini);	// 0x00064EBB
	Bool getAllowMultipleModels();			// 0x00079147
	Int getMaxRandomTextures();				// 0x00079157
	Int getMaxRandomAnimations();			// 0x00079167
	Real getMaxAnimFrameDelta();			// 0x00079176
	Int rva00079186(Int frameCount);
	static void buildFieldParse(MultiIniFieldParse &parse);	// 0x000793E5

	HordeModelLodOptions m_lodOptions[3];	// +0x188 Low, Medium, High
};
typedef char W3DHordeModelDrawModuleDataLodOffset[(offsetof(W3DHordeModelDrawModuleData, m_lodOptions) == 0x188) ? 1 : -1];

typedef char W3DHordeModelDrawModuleDataSize[(sizeof(W3DHordeModelDrawModuleData) == 0x1C4) ? 1 : -1];

#endif
