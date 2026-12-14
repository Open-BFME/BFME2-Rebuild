#pragma once
#ifndef BFME2_PILLAGE_MODULE_H
#define BFME2_PILLAGE_MODULE_H

#include "GameLogic/Module/DamagerModule.h"

class PillageModule : public DamagerModule
{
public:
	virtual NameKeyType getModuleNameKey() const;

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

	UnsignedInt m_numDamageEvents;
};

typedef char PillageModule_size[(sizeof(PillageModule) == 0x1C) ? 1 : -1];

#endif
