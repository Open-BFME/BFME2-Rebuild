// DelayedUpgrade.h: the DelayedUpgrade module. SIZE 0x1C (ModuleFactory operator new).
// Target facts: the constructor 0x004B3C75 calls UpgradeModule first; it stores the
// tables 0x00C573E4 at +0x0, 0x00C57328 at +0xC, 0x00C572E0 at +0x10, 0x00C58790 at +0x18. Members are what xfer (0x004B8710) transfers after UpgradeModule::xfer,
// typed by the Xfer slot each goes through, in that order; m_unk names are offsets
// (no map or donor name established). Bytes xfer does not touch are gaps.
// Overrides of the base tables besides the trio (slot -> target, map name):
//   +0x0 slot 1 -> 0x00497805 ?loadPostProcess@BoneFXDamage@@MAEXXZ
//   +0x10 slot 0 -> 0x00098CBC ?Is_Valid@RegistryClass@@QAE_NXZ
//   +0x10 slot 1 -> 0x004CE27C ?attemptUpgrade@UpgradeMux@@UAE_NABV?$BitFlags@$0IA@@@@Z
//   +0x10 slot 2 -> 0x004CE2B0 ?wouldUpgrade@UpgradeMux@@UBE_NABV?$BitFlags@$0IA@@@@Z
//   +0x10 slot 3 -> 0x004CE4B0 ?resetUpgrade@UpgradeModule@@UAE_NABV?$BitFlags@$0IA@@@@Z
//   +0x10 slot 4 -> 0x0047A699 ?IsCRC@Xfer@@UBE_NXZ
//   +0x10 slot 5 -> 0x004CE270 ?forceRefreshUpgrade@UpgradeMux@@UAEXXZ
//   +0x10 slot 6 -> 0x000B3FD0 ??1Region2D@@QAE@XZ
//   +0x10 slot 7 -> 0x00460AE2 ?vslot07@UpgradeModule@@UBE_NXZ
//   +0x10 slot 9 -> 0x00452354 ?setUpgradeExecuted@UpgradeMux@@UAEX_N@Z
//   +0x10 slot 10 -> 0x004B3CC2 ?upgradeImplementation@DelayedUpgrade@@MAEXXZ
//   +0x10 slot 11 -> 0x00460AAC ?getUpgradeActivationMasks@UpgradeModule@@MBEXAAUUpgradeMaskType@@0@Z
//   +0x10 slot 12 -> 0x00460AD3 ?performUpgradeFX@UpgradeModule@@MAEXXZ
//   +0x10 slot 13 -> 0x00460A98 ?requiresAllActivationUpgrades@UpgradeModule@@MBE_NXZ
//   +0x10 slot 14 -> 0x00460AA2 ?requiresAllConflictingUpgrades@UpgradeModule@@MBE_NXZ
//   +0x10 slot 16 -> 0x004CE397 ?upgradeMuxXfer@UpgradeMux@@MAEXPAVXfer@@@Z
//   +0x10 slot 18 -> 0x000D43D0 ?ControlBarInput@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z
//   +0x10 slot 22 -> 0x0045875F ?getDamage@UpgradeModule@@UAEPAVDamageModuleInterface@@XZ
//   +0x10 slot 28 -> 0x002533D3 ?getDie@DieModule@@UAEPAVDieModuleInterface@@XZ
//   +0x10 slot 61 -> 0x0047A69C ?DoXfer@EmissionVelocityInfo@FXParticleSystem@@UAEXAAVXfer@@@Z
//   +0x10 slot 74 -> 0x0050B238 ?SkipBadBlock@Xfer@@UAEXAAVSnapshot@@I@Z
#pragma once
#ifndef BFME2_DELAYED_UPGRADE_H
#define BFME2_DELAYED_UPGRADE_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/UpgradeModule.h"

class Thing;
class ModuleData;
class Xfer;

class DelayedUpgradeModuleData : public UpgradeModuleData
{
public:
	UnsignedInt m_delayTime;	// DelayTime
};
typedef char DelayedUpgradeModuleData_size[(sizeof(DelayedUpgradeModuleData) == 0x11C) ? 1 : -1];
typedef char DelayedUpgradeModuleData_delayTime[(offsetof(DelayedUpgradeModuleData, m_delayTime) == 0x118) ? 1 : -1];

// What DelayedUpgrade asks each behavior for (BehaviorModuleInterface slot 21).
class DelayedUpgradeUpdateInterface
{
public:
	virtual Bool isTriggeredBy(const UpgradeMaskType &potentialMask) = 0;	// slot 0
	virtual void setDelay(UnsignedInt startingDelay) = 0;					// slot 1
};

// UpgradeModule ends at 0x1C; this class's members follow it.
typedef char DelayedUpgrade_base_size[(sizeof(UpgradeModule) == 0x1C) ? 1 : -1];

class DelayedUpgrade : public UpgradeModule
{
public:
	DelayedUpgrade(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	virtual ~DelayedUpgrade();

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);
	virtual void upgradeImplementation();	// override: upgradeImplementation slot 10 at +0x10 (0x004B3CC2)

public:
protected:
	virtual void upgradeRemovalImplementation() {}	// UpgradeMux slot 8: retail's is the shared empty body 0x000B3FD0
protected:
	virtual void loadPostProcess() { UpgradeModule::loadPostProcess(); }	// retail slot 0x00497805: a jmp to UpgradeModule's, ICF-folded across classes
};
// SIZE 0x1C
typedef char DelayedUpgrade_size[(sizeof(DelayedUpgrade) == 0x1C) ? 1 : -1];

#endif
