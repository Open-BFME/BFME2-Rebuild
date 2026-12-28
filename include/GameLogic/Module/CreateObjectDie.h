// CreateObjectDie.h: the die module that spawns an object where this one died.
// Target facts: DieModule (BehaviorModule + DieModuleInterface at +0x10, size
// 0x14) with onDie at slot 0 of its die table 0x00C4A7DC (0x00485C86); its
// Snapshot class-name getter is 0x00485956 ("CreateObjectDie") and the pool key
// is the static 0x004859EA.
#pragma once
#ifndef BFME2_CREATEOBJECTDIE_H
#define BFME2_CREATEOBJECTDIE_H

#include "GameLogic/Module/DieModule.h"
#include "GameLogic/Module/CreateObjectDieModuleData.h"

class CreateObjectDie : public DieModule
{
public:
	CreateObjectDie(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);

	virtual NameKeyType getModuleNameKey() const;
	virtual void onDie(const DamageInfo *damageInfo);
	virtual const char *GetSnapshotName() const;   // 0x00485956 (literal class-name getter)

	static NameKeyType rva0004859EA();
	const CreateObjectDieModuleData *getCreateObjectDieModuleData() const { return static_cast<const CreateObjectDieModuleData *>(m_moduleData); }

protected:
	virtual ~CreateObjectDie();
	virtual void xfer(Xfer *xfer);
};
// SIZE 0x14

#endif
