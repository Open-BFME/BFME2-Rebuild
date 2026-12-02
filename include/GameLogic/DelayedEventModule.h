// DelayedEventModule.h: the base of the timed campaign events LivingWorldLogic queues (audio, camera, spline camera
// and world text events; the save labels their kind "DelayedEventType"). A Snapshot; LivingWorldLogic destroys the
// events through the virtual destructor in slot 0 and asks each for its type through slot 6.
#pragma once
#ifndef BFME2_DELAYEDEVENTMODULE_H
#define BFME2_DELAYEDEVENTMODULE_H

#include "Common/GameType.h"
#include "Common/Snapshot.h"

class DelayedEventModule : public Snapshot
{
public:
	virtual Bool update() = 0;		// slot 4: runs the event; true once it is done
	// Slot 5: the audio, camera and world text event tables all point it at the shared one-argument stub that
	// returns false; only the spline camera event overrides it.
	virtual Bool isFinished(Bool expired) { return false; }
	virtual Int getType() const = 0;	// slot 6: the DelayedEventType bit of the event

protected:
	virtual void loadPostProcess() {}	// slot 1, the shared empty stub in every event table
	virtual void xfer(Xfer *xfer);
};

#endif
