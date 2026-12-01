#pragma once
#ifndef BFME2_FIRELOGICSYSTEM_H
#define BFME2_FIRELOGICSYSTEM_H

#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"

class Object;
class Xfer;

// The map fire-spread subsystem: tracks per-cell flammability and the burning objects
// registered with it. Saved through its Snapshot base ("FireLogicSystem").
class FireLogicSystem : public SubsystemInterface, public Snapshot
{
public:
	virtual ~FireLogicSystem();

	virtual void init();
	virtual void reset();
	virtual void update();

	// Registration toggles the object's fire cell membership; the object stores a
	// negative cell index while it is not registered.
	void RegisterObject(Object *obj);
	void UnregisterObject(Object *obj);
	void rva00287552(Object *obj, Int registering);

	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

protected:
	virtual void loadPostProcess() {}
};

#endif
