#pragma once
#ifndef BFME2_DAMAGER_MODULE_H
#define BFME2_DAMAGER_MODULE_H

#include "GameLogic/Module/BehaviorModule.h"

class Object;

class DamagerModuleInterface
{
public:
	virtual void onDamageDealt(Int amount, Object *victim) = 0;
	virtual void setTargetObjectID(ObjectID targetID) = 0;

protected:
	ObjectID m_targetObjectID;
};

class DamagerModule : public BehaviorModule, public DamagerModuleInterface
{
public:
	DamagerModule(Thing *thing, const ModuleData *moduleData);
	virtual ~DamagerModule();

	virtual void setTargetObjectID(ObjectID targetID);

protected:
	virtual const char *GetSnapshotName() const;
	virtual void loadPostProcess();
	virtual void xfer(Xfer *xfer);

};

typedef char DamagerModule_size[(sizeof(DamagerModule) == 0x18) ? 1 : -1];

#endif
