// BuildableHeroListUpgrade.h: the BuildableHeroListUpgrade module. SIZE 0x1C (ModuleFactory operator new).
// Target facts: the constructor 0x004B8332 calls UpgradeModule first; it stores the
// tables 0x00C58FB8 at +0x0, 0x00C57328 at +0xC, 0x00C58F70 at +0x10, 0x00C58790 at +0x18. Members are what xfer (0x004B8710) transfers after UpgradeModule::xfer,
// typed by the Xfer slot each goes through, in that order; m_unk names are offsets
// (no map or donor name established). Bytes xfer does not touch are gaps.
// Overrides of the base tables besides the trio (slot -> target, map name):
//   +0x0 slot 1 -> 0x00497805 ?loadPostProcess@BoneFXDamage@@MAEXXZ
//   +0x0 slot 2 -> 0x004B82C5 ?name@Rva004B82C5Named@@QBEPBDXZ
//   +0x0 slot 12 -> 0x00098CBC ?Is_Valid@RegistryClass@@QAE_NXZ
//   +0x0 slot 13 -> 0x004CE27C ?attemptUpgrade@UpgradeMux@@UAE_NABV?$BitFlags@$0IA@@@@Z
//   +0x0 slot 14 -> 0x004CE2B0 ?wouldUpgrade@UpgradeMux@@UBE_NABV?$BitFlags@$0IA@@@@Z
//   +0x0 slot 15 -> 0x004CE4B0 ?resetUpgrade@UpgradeModule@@UAE_NABV?$BitFlags@$0IA@@@@Z
//   +0x0 slot 16 -> 0x0047A699 ?IsCRC@Xfer@@UBE_NXZ
//   +0x0 slot 17 -> 0x004CE270 ?forceRefreshUpgrade@UpgradeMux@@UAEXXZ
//   +0x0 slot 18 -> 0x000B3FD0 ??1Region2D@@QAE@XZ
//   +0x0 slot 19 -> 0x00460AE2 ?vslot07@UpgradeModule@@UBE_NXZ
//   +0x0 slot 20 -> 0x004B8518 ?upgradeRemovalImplementation@AllowBannerSpawnUpgrade@@MAEXXZ
//   +0x0 slot 21 -> 0x00452354 ?setUpgradeExecuted@UpgradeMux@@UAEX_N@Z
//   +0x0 slot 22 -> 0x004B8510 ?upgradeImplementation@AllowBannerSpawnUpgrade@@MAEXXZ
//   +0x0 slot 23 -> 0x00460AAC ?getUpgradeActivationMasks@UpgradeModule@@MBEXAAUUpgradeMaskType@@0@Z
//   +0x0 slot 24 -> 0x00460AD3 ?performUpgradeFX@UpgradeModule@@MAEXXZ
//   +0x0 slot 25 -> 0x00460A98 ?requiresAllActivationUpgrades@UpgradeModule@@MBE_NXZ
//   +0x0 slot 26 -> 0x00460AA2 ?requiresAllConflictingUpgrades@UpgradeModule@@MBE_NXZ
//   +0x0 slot 28 -> 0x004CE397 ?upgradeMuxXfer@UpgradeMux@@MAEXPAVXfer@@@Z
//   +0x0 slot 39 -> 0x0050B238 ?SkipBadBlock@Xfer@@UAEXAAVSnapshot@@I@Z
//   +0x0 slot 40 -> 0x000D43D0 ?ControlBarInput@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z
//   +0x0 slot 50 -> 0x004B86DA ?upgradeRemovalImplementation@CommandPointsUpgrade@@MAEXXZ
//   +0x0 slot 52 -> 0x004B86AE ?upgradeImplementation@CommandPointsUpgrade@@MAEXXZ
//   +0x0 slot 62 -> 0x004B85F4 ?name@Rva004B85F4Named@@QBEPBDXZ
//   +0x10 slot 8 -> 0x004B8484 ?upgradeRemovalImplementation@BuildableHeroListUpgrade@@MAEXXZ
//   +0x10 slot 10 -> 0x004B837F ?upgradeImplementation@BuildableHeroListUpgrade@@MAEXXZ
#pragma once
#ifndef BFME2_BUILDABLE_HERO_LIST_UPGRADE_H
#define BFME2_BUILDABLE_HERO_LIST_UPGRADE_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/UpgradeModule.h"

class Thing;
class ThingTemplate;
class ModuleData;
class Xfer;

// UpgradeModule ends at 0x1C; this class's members follow it.
typedef char BuildableHeroListUpgrade_base_size[(sizeof(UpgradeModule) == 0x1C) ? 1 : -1];

class BuildableHeroListUpgrade : public UpgradeModule
{
public:
	BuildableHeroListUpgrade(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	virtual const char *GetSnapshotName() const;

protected:
	virtual void xfer(Xfer *xfer);
	virtual void upgradeRemovalImplementation();	// override: upgradeRemovalImplementation slot 8 at +0x10 (0x004B8484)
	virtual void upgradeImplementation();	// override: upgradeImplementation slot 10 at +0x10 (0x004B837F)
	void rva004B83D2(const ThingTemplate *unit);	// 0x004B83D2

public:
protected:
	virtual void loadPostProcess() { UpgradeModule::loadPostProcess(); }	// retail slot 0x00497805: a jmp to UpgradeModule's, ICF-folded across classes
};
// SIZE 0x1C
typedef char BuildableHeroListUpgrade_size[(sizeof(BuildableHeroListUpgrade) == 0x1C) ? 1 : -1];

#endif
