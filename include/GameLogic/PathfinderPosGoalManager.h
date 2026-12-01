// PathfinderPosGoalManager.h: the per-object pathfinding goal record Object keeps at +0xA4.
// Target facts: Object's forwarders 0x0028ACCA..0x0028ADB0 test Object +0xA4 for NULL and
// tail-jump to these members (Pathfinder/PathfinderPosGoalManager.cpp, object O004DD619);
// Object::GetGoalLayer 0x0028AD6C reads +0x28 directly (1, the ground layer, without one).
// Method names are the map's; only the members a body proves are typed. SIZE unknown
// (at least 0x4C).
#pragma once
#ifndef BFME2_PATHFINDERPOSGOALMANAGER_H
#define BFME2_PATHFINDERPOSGOALMANAGER_H

#include "Common/GameType.h"
#include "Common/ICoord2D.h"

class Coord3D;
class Object;
class PathfindCell;
class Xfer;

// A goal cell the manager has registered with the pathfinder (0x18 bytes; the
// manager holds three). An unset goal has m_cell.x == INVALID_GOAL_CELL.
// RemoveObjPtr walks the cells from m_firstCell, unlinks the object from each
// cell's m_goalType list and resets the goal. The type name is the map's: the
// ledger names RemoveObjPtr and AddObjPtr with it.
struct Rva004DD843Slot
{
	enum { INVALID_GOAL_CELL = -666666 };

	ICoord2D m_cell;									// +0x00
	Int m_angle;										// +0x08 the facing as one of twelve sectors
	Int m_layer;										// +0x0C a PathfindLayerEnum (the layer transfer and SetGoal take it as an Int)
	Int m_goalType;										// +0x10 which of the cell's goal lists holds the object
	PathfindCell *m_firstCell;							// +0x14
};
typedef char PathfinderPosGoalSlotSize[(sizeof(Rva004DD843Slot) == 0x18) ? 1 : -1];

class PathfinderPosGoalManager
{
public:
	void rva004DD658(Xfer *xfer);						// the goals' transfer
	Bool rva004DD637();									// (Object::IsAtGoalPosition)
	Bool rva004DD80A(Coord3D *pos);						// (Object::GetGoalPosition)
	Real rva004DD843();									// (Object::GetGoalAngle)
	Bool rva004DD84D(Coord3D *pos);						// (Object::GetPathfinderPos)
	void rva004DDD6E();
	void rva004DDD80();
	void rva004DDD92();
	void SetGoal(Int a, Real angle, Int b);
	void rva004DE24B(Int a);
	Bool rva004DE2ED();
	void rva004DE4E2(Int a);
	void rva004DE511(Int a, Int b);
	void RemoveObjPtr(Rva004DD843Slot *goal);
	void AddObjPtr(Rva004DD843Slot *goal);
	void LoadPostProcess();

	Object *m_object;									// +0x00
	Rva004DD843Slot m_pathfinderPos;					// +0x04 (Object::GetPathfinderPos)
	Rva004DD843Slot m_goal;							// +0x1C (Object::GetGoalPosition, GetGoalAngle, GetGoalLayer)
	Rva004DD843Slot m_destination;					// +0x34
};

// The goal angle a sector index stands for.
Real PathfinderGoalSectorAngle(Int sector);

#endif
