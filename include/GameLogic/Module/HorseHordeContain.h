#pragma once
#ifndef BFME2_HORSE_HORDE_CONTAIN_H
#define BFME2_HORSE_HORDE_CONTAIN_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/HordeContain.h"

class Thing;
class ModuleData;
class Xfer;
class Object;
struct Coord3D;

// Horse formations use the shared horde layout.
class HorseHordeContain : public HordeContain
{
public:
	HorseHordeContain(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	virtual ~HorseHordeContain();
	virtual void returnToFormation(Bool flag);
	virtual void hordeSlot15();
	// HorseHordeContain's own primary slots 39..42 (after HordeContain's 31..38).
	virtual void horseSlot39(Int) {}
	virtual void attackTarget(Object *victim);
	virtual Bool horseSlot41(Int) { return false; }
	virtual void moveToPosition(const Coord3D *position, CommandSourceType cmdSource);
	virtual Bool hordeSlot112(Real angle);	// HordeContainInterface slot 112

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);
	virtual void loadPostProcess();	// 0x0047A69F, shared with AODHordeContain

public:
	virtual void rva00470DC1();	// primary slot 35, 0x004766E3
	virtual void rva00474842(Object *unit, const Coord3D *position, Real angle, Bool flag);	// primary slot 36, 0x00476D77
	virtual void slot42(const Object *obj);	// HordeContainInterface slot 42, 0x004766BE
};
typedef char HorseHordeContain_size[(sizeof(HorseHordeContain) == 0x30C) ? 1 : -1];

#endif
