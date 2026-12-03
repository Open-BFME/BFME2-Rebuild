// CurseSpecialPower.h: the CurseSpecialPower module. SIZE 0x88 (ModuleFactory operator new).
// Target facts: the constructor 0x004CCD7F calls SpecialAbilityUpdate first; it stores the
// tables 0x00C5F850 at +0x0, 0x00C4D640 at +0xC, 0x00C4DEE8 at +0x10, 0x00C552A4 at +0x20. Members are what xfer (0x004CE0BE) transfers after SpecialAbilityUpdate::xfer,
// typed by the Xfer slot each goes through, in that order; m_unk names are offsets
// (no map or donor name established). Bytes xfer does not touch are gaps.
// Overrides of the base tables besides the trio (slot -> target, map name):
//   +0x0 slot 1 -> 0x00483CEF ?loadPostProcess@ObjectDefectionHelper@@MAEXXZ
//   +0x0 slot 2 -> 0x004CCDB0 ?Rva004CCDB0Get@@YAHXZ
//   +0x0 slot 17 -> 0x004CCEEE ?triggerAbilityEffect@CurseSpecialPower@@UAEXXZ
#pragma once
#ifndef BFME2_CURSE_SPECIAL_POWER_H
#define BFME2_CURSE_SPECIAL_POWER_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/SpecialAbilityUpdate.h"
#include "GameLogic/Module/CurseSpecialPowerModuleData.h"

class Thing;
class ModuleData;
class Xfer;
class Object;

// SpecialAbilityUpdate ends at 0x88; this class's members follow it.
typedef char CurseSpecialPower_base_size[(sizeof(SpecialAbilityUpdate) == 0x88) ? 1 : -1];

class CurseSpecialPower : public SpecialAbilityUpdate
{
public:
	CurseSpecialPower(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	virtual ~CurseSpecialPower();
	const CurseSpecialPowerModuleData *getCurseSpecialPowerModuleData() const { return static_cast<const CurseSpecialPowerModuleData *>(m_moduleData); }
	void curseTarget(Object *target);
	virtual void triggerAbilityEffect();	// override: triggerAbilityEffect slot 17 at +0x0 (0x004CCEEE)

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

public:
protected:
	virtual void loadPostProcess() { UpdateModule::loadPostProcess(); }	// retail slot 0x00497805: a jmp to UpdateModule's, ICF-folded across classes
};
// SIZE 0x88
typedef char CurseSpecialPower_size[(sizeof(CurseSpecialPower) == 0x88) ? 1 : -1];

#endif
