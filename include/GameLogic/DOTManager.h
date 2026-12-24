// DOTManager.h: the objects that take damage over time (GameLogic +0x174). SIZE 0x10.
// Target facts: the constructor 0x0043B6D7 stores the table at VA 0x00C3D5F0 and builds a tree at +0x04. Slot 1 of
// that table is the empty body 0x000B3FD0, slot 2 (0x0043B696) returns "DOTManager". The tree's nodes are
// 0x9C bytes: the object id at +0x10 and a DOTInfo at +0x14 (node allocation 0x0043B30F, copy 0x0043B25B).
#pragma once
#ifndef BFME2_DOTMANAGER_H
#define BFME2_DOTMANAGER_H

#include <set>
#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "GameLogic/Damage.h"

class Xfer;

// One object's damage over time. SIZE 0x88. The class name is ours. DOTNugget 0x0050B16F fills one from its
// INI fields: DamageInterval goes to m_interval, frame + DamageInterval to m_nextFrame and
// frame + DamageDuration to m_endFrame.
class DOTInfo
{
public:
	void xfer(Xfer *xfer);						// 0x0043B0B1

	DamageInfo m_damage;						// +0x00
	UnsignedInt m_interval;						// +0x7C, frames between two hits
	UnsignedInt m_endFrame;						// +0x80
	UnsignedInt m_nextFrame;					// +0x84
};
typedef char DOTInfo_size[(sizeof(DOTInfo) == 0x88) ? 1 : -1];

class DOTManager : public Snapshot
{
public:
	DOTManager();								// 0x0043B6D7
	virtual ~DOTManager();						// slot 0, deleting 0x0043B709, body 0x0043B660

	Bool isOtherStronger(const DOTInfo *current, const DOTInfo *other);	// 0x0043B0EA (the name is ours): compares amount times remaining frames
	void rva0043B278(ObjectID id, Int type);	// 0x0043B278
	void rva0043B2A4Clear(ObjectID id, Int type);	// 0x0043B2A4
	UnsignedInt rva0043B72D(Int objectID);		// 0x0043B72D

protected:
	virtual void loadPostProcess() {}			// slot 1
	virtual const char *GetSnapshotName() const;	// slot 2, 0x0043B696
	virtual void xfer(Xfer *xfer);				// slot 3, 0x0043B920

private:
	_STL::set<Int> m_objects;					// +0x04; retail has a map from the object id to a DOTInfo here
};
typedef char DOTManager_size[(sizeof(DOTManager) == 0x10) ? 1 : -1];

#endif
