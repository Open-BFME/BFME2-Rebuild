// GettingBuiltBehavior.h: the behavior of a structure while it is being built or rebuilt.
// It derives from UpdateModule (size 0x20) plus GettingBuiltBehaviorInterface at +0x20, so
// the members start at +0x24. Overrides that only the interface declares are compiled with the
// interface's `this`. Only the members the written functions use are named so far.
#pragma once
#ifndef BFME2_GETTING_BUILT_BEHAVIOR_H
#define BFME2_GETTING_BUILT_BEHAVIOR_H

#include "Common/GameType.h"
#include "Common/GameAudio.h"
#include "GameLogic/Module/UpdateModule.h"
#include "GameLogic/Module/GettingBuiltBehaviorInterface.h"

class GettingBuiltBehavior : public UpdateModule, public GettingBuiltBehaviorInterface
{
public:
	virtual NameKeyType getModuleNameKey() const;

	virtual void vslot5();
	virtual void setRebuildFromHole(Bool rebuilding);
	virtual void mapLoadPostProcess(const Dict *);
	virtual void onDelete();
	virtual void onObjectCreated();
	virtual UpdateSleepTime update();
	Bool isValid();

protected:
	virtual const char *GetSnapshotName() const;
	virtual void loadPostProcess();
	virtual void xfer(Xfer *xfer);
	AudioHandle m_unk0x24;
	UnsignedByte m_unk0x28[0xA];
	Bool m_unk0x32;
	UnsignedByte m_unk0x33[3];
	Bool m_rebuildingFromHole;	// 0x36
};

#endif
