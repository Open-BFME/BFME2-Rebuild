#pragma once
#include "GameLogic/Module/UpdateModule.h"
#include "Common/BitFlags11.h"
class DetachableRiderUpdate : public UpdateModule
{
public:
 DetachableRiderUpdate(Thing *,const ModuleData *);
 static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
 virtual ~DetachableRiderUpdate();
 virtual NameKeyType getModuleNameKey() const;
 virtual UpdateSleepTime update();
 virtual DisabledMaskType getDisabledTypesToProcess() const;
 void rva004AE8FA();
 void killRider();
protected:
 virtual const char *GetSnapshotName() const;
 virtual void xfer(Xfer *);
private:
 bool m_active; // 0x20
 bool m_riderIndex; // True selects the second entry; serialized as a bool.
protected:
	virtual void loadPostProcess() { UpdateModule::loadPostProcess(); }	// retail slot 1 0x00497805: a jmp to UpdateModule's
};
// SIZE 0x24
