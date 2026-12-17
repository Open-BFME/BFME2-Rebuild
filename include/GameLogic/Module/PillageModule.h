#pragma once
#ifndef BFME2_PILLAGE_MODULE_H
#define BFME2_PILLAGE_MODULE_H

#include "GameLogic/Module/DamagerModule.h"

class PillageModule : public DamagerModule
{
public:
	PillageModule(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);

	virtual NameKeyType getModuleNameKey() const;
	virtual void onDamageDealt(Int amount, Object *victim);

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

	UnsignedInt m_numDamageEvents;
};

typedef char PillageModule_size[(sizeof(PillageModule) == 0x1C) ? 1 : -1];

#endif
