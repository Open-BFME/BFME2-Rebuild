// PathfinderPosGoalManager.h: the per-object pathfinding goal record Object keeps at +0xA4.
// Target facts: Object's forwarders 0x0028ACCA..0x0028ADB0 test Object +0xA4 for NULL and
// tail-jump to these members (Pathfinder/PathfinderPosGoalManager.cpp, object O004DD619);
// Object::GetGoalLayer 0x0028AD6C reads +0x28 directly (1, the ground layer, without one).
// Method names are the map's; only the members a body proves are typed. SIZE unknown
// (at least 0x2C).
#pragma once
#ifndef BFME2_PATHFINDERPOSGOALMANAGER_H
#define BFME2_PATHFINDERPOSGOALMANAGER_H

#include "Common/GameType.h"
#include "Common/ICoord2D.h"

class Coord3D;
class Object;
class Xfer;

struct Rva004DD843Slot
{
	ICoord2D m_cell;
	Int m_angle;
	Int m_layer;
	Int m_state;			// +0x10 which object list of a cell's info the slot's links join (LoadPostProcess sets 3 or 4 for the first slot, 0 or 2 for the second)
	Int m_unk0x14;
};

class PathfinderPosGoalManager
{
public:
	~PathfinderPosGoalManager();
	Bool rva004DD637();									// (Object::IsAtGoalPosition)
	void rva004DD658(Xfer *xfer);
	Bool rva004DD80A(Coord3D *pos);						// (Object::GetGoalPosition)
	Real rva004DD843();									// (Object::GetGoalAngle)
	Bool rva004DD84D(Coord3D *pos);						// (Object::GetPathfinderPos)
	void rva004DDD6E();
	void rva004DDD80();
	void rva004DDD92();
	void RemoveObjPtr(Rva004DD843Slot *slot);
	void SetGoal(Int a, Real angle, Int b);
	void rva004DE24B(Int a);
	Bool rva004DE2ED();
	void LoadPostProcess();
	void AddObjPtr(Rva004DD843Slot *slot);
	void rva004DE4E2(Int a);
	void rva004DE511(Int a, Int b);

	Object *m_object;									// +0x00 the owner (LoadPostProcess reads its template and AI)
	Rva004DD843Slot m_slot04;
	Rva004DD843Slot m_slot1C;							// m_layer is +0x28 (Object::GetGoalLayer 0x0028AD6C)
	Rva004DD843Slot m_slot34;
};

#endif
