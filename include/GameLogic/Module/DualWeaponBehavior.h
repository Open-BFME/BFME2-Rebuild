// DualWeaponBehavior.h:
// name, size, bases and virtual order are retail facts given below.
// DualWeaponBehavior.h: the DualWeaponBehavior module. SIZE 0x28 (ModuleFactory operator new).
// Target facts: the constructor 0x0045AE55 calls UpdateModule first; it stores the
// tables 0x00C417A4 at +0x0, 0x00BEFF90 at +0xC, 0x00C41798 at +0x10. Members are what xfer (0x0045AEC9) transfers after UpdateModule::xfer,
// typed by the Xfer slot each goes through, in that order; m_unk names are offsets
// (no map or donor name established). Bytes xfer does not touch are gaps.
// Overrides of the base tables besides the trio (slot -> target, map name):
//   +0x0 slot 1 -> 0x00497805 ?loadPostProcess@BoneFXDamage@@MAEXXZ
//   +0x0 slot 2 -> 0x0045ADDA ?name@DualWeaponBehavior@@QBEPBDXZ
//   +0x10 slot 0 -> 0x0045AF14 ?update@DualWeaponBehavior@@UAE?AW4UpdateSleepTime@@XZ
// Not established: transfers xfer makes that this view cannot place: ?xfer@UpdateModule@@UAEXPAVXfer@@@Z ?.
#pragma once
#ifndef BFME2_DUAL_WEAPON_BEHAVIOR_H
#define BFME2_DUAL_WEAPON_BEHAVIOR_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/UpdateModule.h"

class Thing;
class ModuleData;
class Xfer;

// UpdateModule ends at 0x20; this class's members follow it.
typedef char DualWeaponBehavior_base_size[(sizeof(UpdateModule) == 0x20) ? 1 : -1];

class DualWeaponBehavior : public UpdateModule
{
public:
	DualWeaponBehavior(Thing *thing, const ModuleData *moduleData);
	virtual ~DualWeaponBehavior();
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	virtual UpdateSleepTime update();		// UpdateModuleInterface slot 0 (pure in UpdateModule)
	virtual const char *GetSnapshotName() const;
	const char *name() const;

protected:
	virtual void xfer(Xfer *xfer);

public:
	Bool m_unk0x20;                                // +0x20; xfer Bool
	UnsignedInt m_unk0x24;                         // +0x24; xfer UnsignedInt
protected:
	virtual void loadPostProcess() { UpdateModule::loadPostProcess(); }	// retail slot 1 0x00497805: a jmp to UpdateModule's
};
// SIZE 0x28
typedef char DualWeaponBehavior_size[(sizeof(DualWeaponBehavior) == 0x28) ? 1 : -1];
typedef char DualWeaponBehavior_off_m_unk0x20[(offsetof(DualWeaponBehavior, m_unk0x20) == 0x20) ? 1 : -1];
typedef char DualWeaponBehavior_off_m_unk0x24[(offsetof(DualWeaponBehavior, m_unk0x24) == 0x24) ? 1 : -1];

#endif
