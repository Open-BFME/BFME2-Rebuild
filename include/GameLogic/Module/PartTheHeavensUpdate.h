// PartTheHeavensUpdate.h:
// name, size, bases and virtual order are retail facts given below.
// PartTheHeavensUpdate.h: the PartTheHeavensUpdate module. SIZE 0x28 (ModuleFactory operator new).
// Target facts: the constructor 0x004AC998 calls UpdateModule first; it stores the
// tables 0x00C54DA4 at +0x0, 0x00BEFF90 at +0xC, 0x00C54D98 at +0x10. Members are what xfer (0x004ACAAA) transfers after UpdateModule::xfer,
// typed by the Xfer slot each goes through, in that order; m_unk names are offsets
// (no map or donor name established). Bytes xfer does not touch are gaps.
// Overrides of the base tables besides the trio (slot -> target, map name):
//   +0x0 slot 1 -> 0x004ACBE8 ?loadPostProcess@PartTheHeavensUpdate@@MAEXXZ
//   +0x10 slot 0 -> 0x004ACBB3 ?update@PartTheHeavensUpdate@@UAE?AW4UpdateSleepTime@@XZ
// Not established: transfers xfer makes that this view cannot place: slot10 ?.
#pragma once
#ifndef BFME2_PART_THE_HEAVENS_UPDATE_H
#define BFME2_PART_THE_HEAVENS_UPDATE_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/UpdateModule.h"

class Thing;
class ModuleData;
class Xfer;
class ShadowBase;

// UpdateModule ends at 0x20; this class's members follow it.
typedef char PartTheHeavensUpdate_base_size[(sizeof(UpdateModule) == 0x20) ? 1 : -1];

class PartTheHeavensUpdate : public UpdateModule
{
public:
	PartTheHeavensUpdate(Thing *thing, const ModuleData *moduleData);
	virtual ~PartTheHeavensUpdate();
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	virtual UpdateSleepTime update();	// override: update slot 0 at +0x10 (0x004ACBB3)

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);
	virtual void loadPostProcess();	// override: loadPostProcess slot 1 at +0x0 (0x004ACBE8)

private:
	void rva004AC9FA(Int elapsed);	// (update: frames since +0x20)
	void rva004ACADA();	// (update on the first frame, loadPostProcess)

public:
	UnsignedInt m_unk0x20;                         // +0x20; xfer UnsignedInt
	ShadowBase *m_shadow;                          // +0x24: released by the destructor; the constructor clears it
};
// SIZE 0x28
typedef char PartTheHeavensUpdate_size[(sizeof(PartTheHeavensUpdate) == 0x28) ? 1 : -1];
typedef char PartTheHeavensUpdate_off_m_unk0x20[(offsetof(PartTheHeavensUpdate, m_unk0x20) == 0x20) ? 1 : -1];

#endif
