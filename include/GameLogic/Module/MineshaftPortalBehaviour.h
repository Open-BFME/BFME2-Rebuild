// MineshaftPortalBehaviour: the MineshaftPortalBehaviour update module. SIZE 0x3C: UpdateModule (0x20), then the die
// interface at +0x20 and the create interface at +0x24. The constructor (0x00373096) stores both interfaces' own
// tables before the leaf tables, and behavior slots 3 and 7 return those offsets. The members follow: the vector of
// arriving object IDs update (0x00373B70) walks, the portal's waypoint and the two Bools xfer (0x00373A0F) saves.
#pragma once
#ifndef BFME2_MINESHAFT_PORTAL_BEHAVIOUR_H
#define BFME2_MINESHAFT_PORTAL_BEHAVIOUR_H

#include <stddef.h>
#include <vector>
#include "Common/GameType.h"
#include "GameLogic/Module/CreateModule.h"
#include "GameLogic/Module/DieModuleInterface.h"
#include "GameLogic/Module/UpdateModule.h"

class Thing;
class ModuleData;
class Object;
class Waypoint;
class Xfer;

// UpdateModule ends at 0x20; this class's members follow it.
typedef char MineshaftPortalBehaviour_base_size[(sizeof(UpdateModule) == 0x20) ? 1 : -1];

class MineshaftPortalBehaviour : public UpdateModule,
	public DieModuleInterface,
	public CreateModuleInterface
{
public:
	MineshaftPortalBehaviour(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	virtual UpdateSleepTime update();		// UpdateModuleInterface slot 0 (pure in UpdateModule)
	virtual void xfer(Xfer *xfer);

	virtual CreateModuleInterface *getCreate() { return this; }
	virtual DieModuleInterface *getDie() { return this; }

	virtual void onDie(const DamageInfo *damageInfo);
	virtual void onCreate() {}							// shared empty body 0x000B3FD0
	virtual void onBuildComplete();						// 0x00372DA6 clears m_underConstruction
	virtual void vslot02() {}							// shared empty body 0x000B3FD0
	virtual Bool shouldDoOnBuildComplete() const { return true; }	// 0x0050B5C6

	void Init();										// 0x00373373 removes the portal's waypoint
	void addArrivingObject(Object *object);			// appends the object's ID to m_arrivingObjects
	void createWaypoint();								// 0x003738F6

	virtual ~MineshaftPortalBehaviour() { Init(); }		// COMDAT 0x0037343B

protected:
	virtual const char *GetSnapshotName() const;

public:
	_STL::vector<ObjectID> m_arrivingObjects;		// +0x28; addArrivingObject 0x003734A4 appends to it
	Waypoint *m_waypoint;							// +0x34; createWaypoint stores it
	Bool m_hasWaypoint;								// +0x38; set by createWaypoint, cleared by Init
	Bool m_underConstruction;						// +0x39; update waits until onBuildComplete clears it
protected:
	virtual void loadPostProcess() { UpdateModule::loadPostProcess(); }	// retail slot 1 0x00497805: a jmp to UpdateModule's
};
// SIZE 0x3C
typedef char MineshaftPortalBehaviour_size[(sizeof(MineshaftPortalBehaviour) == 0x3C) ? 1 : -1];
typedef char MineshaftPortalBehaviour_off_m_arrivingObjects[(offsetof(MineshaftPortalBehaviour, m_arrivingObjects) == 0x28) ? 1 : -1];
typedef char MineshaftPortalBehaviour_off_m_waypoint[(offsetof(MineshaftPortalBehaviour, m_waypoint) == 0x34) ? 1 : -1];
typedef char MineshaftPortalBehaviour_off_m_hasWaypoint[(offsetof(MineshaftPortalBehaviour, m_hasWaypoint) == 0x38) ? 1 : -1];
typedef char MineshaftPortalBehaviour_off_m_underConstruction[(offsetof(MineshaftPortalBehaviour, m_underConstruction) == 0x39) ? 1 : -1];

#endif
