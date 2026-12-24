// ClientBehaviorModule.h: the base of BFME 2's client behavior modules, the Drawable's third module list.
// It adds no data to DrawableModule (sizeof 0xC); its table adds slots 11-18 after DrawableModule's 11.
// Slot 11 is Drawable::reactToTransformChange's per-module call; slot 18 is the Drawable's second-list walk.
// Slots 13-15 and 17 are not identified yet: declare them before compiling any table of this class.
#pragma once
#ifndef BFME2_CLIENT_BEHAVIOR_MODULE_H
#define BFME2_CLIENT_BEHAVIOR_MODULE_H

#include "Common/GameType.h"
#include "GameLogic/Module/Module.h"

class Matrix3D;
class Coord3D;

// The interface a client behavior module hands out from slot 16 when it wants a call as its drawable is created.
class ClientCreateModuleInterface
{
public:
	virtual void onClientCreate() = 0;													// slot 0
};

// The interface a client behavior module hands out from slot 12 when it wants to know whether its drawable can be heard (role names).
class ClientAudibleModuleInterface
{
public:
	virtual void onSetAudible() = 0;													// slot 0, Drawable::setAudible
	virtual void onSetInaudible() = 0;													// slot 1, Drawable::setInaudible
};

class ClientBehaviorModule : public DrawableModule
{
public:
	ClientBehaviorModule(Thing *thing, const ModuleData *moduleData) : DrawableModule(thing, moduleData) {}
	virtual void reactToTransformChange(const Matrix3D *oldMtx, const Coord3D *oldPos, Real oldAngle) {}	// slot 11, folded `ret 0Ch`
	virtual ClientAudibleModuleInterface *getClientAudible() { return 0; }							// slot 12
	virtual void vslot13() {}
	virtual void vslot14() {}
	virtual void vslot15() {}
	virtual ClientCreateModuleInterface *getClientCreate() { return 0; }								// slot 16, ThingFactory::newDrawable's per-module call
	virtual void vslot17() {}
	virtual void vslot18() {}																			// slot 18
};
// SIZE 0xC
typedef char ClientBehaviorModuleSize[(sizeof(ClientBehaviorModule) == 0xC) ? 1 : -1];

#endif
