// BroadcastStealthUpdate.h:
// name, size, bases and virtual order are retail facts given below.
// BroadcastStealthUpdate.h: the BroadcastStealthUpdate module. SIZE 0x2C (ModuleFactory operator new).
// Target facts: the constructor 0x004A342E calls UpdateModule first; it stores the
// tables 0x00C52364 at +0x0, 0x00C49F78 at +0xC, 0x00C52358 at +0x10. Members are what xfer (0x004A3752) transfers after UpdateModule::xfer,
// typed by the Xfer slot each goes through, in that order; m_unk names are offsets
// (no map or donor name established). Bytes xfer does not touch are gaps.
// Overrides of the base tables besides the trio (slot -> target, map name):
//   +0x0 slot 1 -> 0x00497805 ?loadPostProcess@BoneFXDamage@@MAEXXZ
//   +0xC slot 10 -> 0x004543A9 ?getUpdateExitInterface@QueueProductionExitUpdate@@UAEPAVExitInterface@@XZ
//   +0xC slot 48 -> 0x004B7BAA ?loadPostProcess@AudioLoopUpgrade@@MAEXXZ
//   +0xC slot 49 -> 0x00484181 ?name@Rva00484181Named@@QBEPBDXZ
//   +0x10 slot 0 -> 0x004A35C9 ?update@BroadcastStealthUpdate@@UAE?AW4UpdateSleepTime@@XZ
// Not established: transfers xfer makes that this view cannot place: slot10 ?, slot8 ?.
#pragma once
#ifndef BFME2_BROADCAST_STEALTH_UPDATE_H
#define BFME2_BROADCAST_STEALTH_UPDATE_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/UpdateModule.h"
#include "GameLogic/Module/UpgradeModule.h"
#include "GameLogic/Module/BroadcastStealthUpdateModuleData.h"
#include "Common/StlList.h"

class Thing;
class ModuleData;
class Xfer;

// UpdateModule ends at 0x20; this class's members follow it.
typedef char BroadcastStealthUpdate_base_size[(sizeof(UpdateModule) == 0x20) ? 1 : -1];

class BroadcastStealthUpdate : public UpdateModule, public UpgradeMux
{
public:
	virtual UpgradeModuleInterface *getUpgrade() { return this; }
	BroadcastStealthUpdate(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	virtual ~BroadcastStealthUpdate();
	virtual UpdateSleepTime update();	// override: update slot 0 at +0x10 (0x004A35C9)

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

	const BroadcastStealthUpdateModuleData *getBroadcastStealthUpdateModuleData() const { return static_cast<const BroadcastStealthUpdateModuleData *>(m_moduleData); }

	// UpgradeMux (table 0x00C52310 at +0x20)
	virtual void upgradeRemovalImplementation();						// slot 8 (folded body 0x004B471F)
	virtual void upgradeImplementation();								// slot 10 (folded body 0x004A33E0)
	virtual void getUpgradeActivationMasks(UpgradeMaskType &activation, UpgradeMaskType &conflicting) const;	// slot 11, 0x004A350B
	virtual void performUpgradeFX();									// slot 12, 0x004A3532
	virtual Bool requiresAllActivationUpgrades() const;					// slot 13, 0x004A3541
	virtual Bool requiresAllConflictingUpgrades() const;				// slot 14, 0x004A354B
	virtual void processUpgradeRemoval() { getBroadcastStealthUpdateModuleData()->m_upgradeMuxData.muxDataProcessUpgradeRemoval(getObject()); }	// slot 15: retail 0x004A3532, ICF-folded with performUpgradeFX

public:
	_STL::list<ObjectID> m_affectedObjects;                // +0x28; xfer saves its count and each ID
protected:
	virtual void loadPostProcess() { UpdateModule::loadPostProcess(); }	// retail slot 1 0x00497805: a jmp to UpdateModule's
};
// SIZE 0x2C
typedef char BroadcastStealthUpdate_size[(sizeof(BroadcastStealthUpdate) == 0x2C) ? 1 : -1];
typedef char BroadcastStealthUpdate_off_m_affectedObjects[(offsetof(BroadcastStealthUpdate, m_affectedObjects) == 0x28) ? 1 : -1];

#endif
