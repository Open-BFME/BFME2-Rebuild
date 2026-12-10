// W3DLightDrawModuleData.h: the INI data of the light draw module.
// Target facts (retail game.dat 1.06):
// - Layout: ModuleData, then the Ambient, Diffuse and Specular colours, Radius, Intensity,
//   flicker and pulse amplitude/frequency pairs and AttachToBoneInAnotherModule (AsciiString).
// - The constructor does not call a base constructor: it stores its own vtable and the defaults
//   (colours zero, radius a large default, intensity 1).
// - The destructor releases AttachToBoneInAnotherModule, then the base chain.
#pragma once
#ifndef BFME2_W3DLIGHTDRAWMODULEDATA_H
#define BFME2_W3DLIGHTDRAWMODULEDATA_H

#include "Common/AsciiString.h"
#include "Common/RGBColor.h"
#include "GameLogic/Module/ModuleData.h"

class MultiIniFieldParse;

class W3DLightDrawModuleData : public ModuleData
{
public:
	W3DLightDrawModuleData();
	virtual ~W3DLightDrawModuleData();
	static void buildFieldParse(MultiIniFieldParse &parse);

	RGBColor Ambient;
	RGBColor Diffuse;
	RGBColor Specular;
	Real Radius;
	Real Intensity;
	Real FlickerAmplitude;
	Real FlickerFrequency;
	Real PulseAmplitude;
	Real PulseFrequency;
	AsciiString AttachToBoneInAnotherModule;
};
// SIZE: 72 bytes
typedef char W3DLightDrawModuleData_size[(sizeof(W3DLightDrawModuleData) == 72) ? 1 : -1];

#endif
