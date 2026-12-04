// ClientBehaviorModule.h: the base of BFME 2's client behavior modules, the Drawable's third module list.
// It adds no data to DrawableModule (sizeof 0xC); its table adds slots 11-18 after DrawableModule's 11.
// Only slot 11 is declared so far: Drawable::reactToTransformChange passes its three arguments to every
// module of the list through it. Declare slots 12-18 before compiling any table of this class.
#pragma once
#ifndef BFME2_CLIENT_BEHAVIOR_MODULE_H
#define BFME2_CLIENT_BEHAVIOR_MODULE_H

#include "Common/GameType.h"
#include "GameLogic/Module/Module.h"

class Matrix3D;
class Coord3D;

class ClientBehaviorModule : public DrawableModule
{
public:
	ClientBehaviorModule(Thing *thing, const ModuleData *moduleData) : DrawableModule(thing, moduleData) {}
	virtual void reactToTransformChange(const Matrix3D *oldMtx, const Coord3D *oldPos, Real oldAngle) {}	// slot 11, folded `ret 0Ch`
};
// SIZE 0xC
typedef char ClientBehaviorModuleSize[(sizeof(ClientBehaviorModule) == 0xC) ? 1 : -1];

#endif
