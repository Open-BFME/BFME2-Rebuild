// DeflectSpecialPower.h: the deflect power (an update-module special power that also collides). SIZE 0x40.
// Target facts (retail game.dat 1.06): its constructor 0x004C545D calls SpecialPowerUpdateModule's
// constructor 0x0058959A; the destructor 0x004C54BE tail-calls SpecialPowerUpdateModule's 0x00589079; xfer
// 0x004C5571 is Version(1, 1), SpecialPowerUpdateModule::xfer, an IsLightCRC early-out, then the bytes at +0x3C
// and +0x3D. The CollideModuleInterface base sits at +0x38 (onCollide 0x004C55B2).
#pragma once
#ifndef BFME2_DEFLECTSPECIALPOWER_H
#define BFME2_DEFLECTSPECIALPOWER_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/SpecialPowerUpdateModule.h"
#include "GameLogic/Module/CollideModule.h"

class Thing;
class Object;
class Coord3D;
class ModuleData;
class Xfer;

class DeflectSpecialPower : public SpecialPowerUpdateModule, public CollideModuleInterface
{
public:
	DeflectSpecialPower(Thing *thing, const ModuleData *moduleData);	// 0x004C545D
	virtual ~DeflectSpecialPower();
	virtual NameKeyType getModuleNameKey() const;
	virtual void initiateIntentToDoSpecialPower(const SpecialPowerTemplate *specialPowerTemplate,
		const Object *targetObj, const Coord3D *targetPos, unsigned int commandOptions,
		const Waypoint *way);											// SpecialPowerUpdateInterface slot 0, 0x004C5551
	virtual UpdateSleepTime update();									// UpdateModuleInterface slot 0, 0x004C55FC
	virtual void onCollide(Object *other, const Coord3D *loc, const Coord3D *normal);	// CollideModuleInterface slot 0, 0x004C55B2
	virtual CollideModuleInterface *getCollide();						// BehaviorModuleInterface slot 1, 0x004C54B1: this as its CollideModule base

protected:
	virtual void xfer(Xfer *xfer);

	Bool m_unk0x3C;		// +0x3C xfer bool
	Bool m_unk0x3D;		// +0x3D xfer bool
protected:
	virtual void loadPostProcess() { SpecialPowerUpdateModule::loadPostProcess(); }	// retail slot 1 0x00483CEF: a jmp to SpecialPowerUpdateModule's
	virtual const char *GetSnapshotName() const;
};

#endif
