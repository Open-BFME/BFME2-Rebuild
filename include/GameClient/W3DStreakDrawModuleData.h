// W3DStreakDrawModuleData.h: the INI data of the streak draw module.
// Target facts (retail game.dat 1.06):
// - Layout: ModuleData, then Length, Width, Additive, the Color, NumSegments, the Texture name and the
//   WeatherTexture list (a vector of eight-byte fire-effect entries).
// - The constructor does not call a base constructor: it stores its own vtable and the defaults
//   (length 50, width 0.5, additive, white, five segments).
// - The destructor releases the WeatherTexture list and the Texture name, then restores Snapshot's table.
#pragma once
#ifndef BFME2_W3DSTREAKDRAWMODULEDATA_H
#define BFME2_W3DSTREAKDRAWMODULEDATA_H

#include <vector>
#include "Common/AsciiString.h"
#include "Common/FireFX.h"
#include "Common/RGBColor.h"
#include "GameLogic/Module/ModuleData.h"

class MultiIniFieldParse;

class W3DStreakDrawModuleData : public ModuleData
{
public:
	W3DStreakDrawModuleData();
	virtual ~W3DStreakDrawModuleData();
	static void buildFieldParse(MultiIniFieldParse &parse);
	static ModuleData *friend_newModuleData(INI *ini);

	Real Length;
	Real Width;
	Bool Additive;
	RGBColor Color;
	UnsignedInt NumSegments;
	AsciiString Texture;
	_STL::vector<TreeKey00242F5E> WeatherTexture;
};
// SIZE: 52 bytes
typedef char W3DStreakDrawModuleData_size[(sizeof(W3DStreakDrawModuleData) == 52) ? 1 : -1];

#endif
