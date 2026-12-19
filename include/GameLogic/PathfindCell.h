// PathfindCell.h: one pathfinding grid cell (WorldBuilder: pathfinder\pathfinder_cell.h,
// unit Pathfinder/pathfinder_cell.cpp).
// Target facts (retail game.dat):
// - SIZE 0x10: PathfindLayer::getCell 0x00366626 indexes a column as y*0x10, and
//   PathfindLayer's reset 0x003667D4 runs `delete []` (vector deleting dtor
//   0x002E70E8) on the cell block, so the class has a destructor.
// - +0x00 the per-search info block (SetParentCell 0x0052DAC4, SetOpen 0x0052DAE9,
//   StartPathfind 0x0052DA95 and IsObstaclePresent 0x002E6C23 all go through it).
// - +0x04 a word zeroed and +0x08 a 16-bit field set to 0xFFFF by 0x0052DED3.
// - Ctor 0x0052DFF2: no info block, then 0x0052DED3.
// - +0x0C a 32-bit bitfield: the cell type in bits 0..3 (getCell rejects type 5;
//   IsObstaclePresent tests type 4), the layer in bits 4..9, bit 16 pinched
//   (setPinched 0x0052E0FC), the top byte kept by 0x0052DED3. Bits 10..15 and
//   17..22 are not named yet.
#pragma once
#ifndef BFME2_PATHFINDCELL_H
#define BFME2_PATHFINDCELL_H

#include <stddef.h>
#include "Common/ICoord2D.h"
#include "Common/GameType.h"

class Object;
class Xfer;
struct ICoord2D;

class Waypoint;
class PathfindCell;

// One entry of a cell's object lists (16 bytes): the next link at +0x00 and the object at +0x08
// (DoXfer 0x0052D84C walks each list and transfers the objects' IDs). The goal manager's cell
// visitor fills the other two words: the owner's earlier cell at +0x04 and the cell at +0x0C.
struct PathfindCellObjectLink
{
	PathfindCellObjectLink *m_next;					// +0x00
	PathfindCell *m_ownerNextCell;					// +0x04
	Object *m_object;								// +0x08
	PathfindCell *m_cell;							// +0x0C
};

// The per-search block a cell borrows (Zero Hour's PathfindCellInfo). Only the
// obstacle ID is placed so far: IsObstaclePresent 0x002E6C23 and the zone-change
// walk callback 0x002E7261 read +0x28, which is Zero Hour's m_obstacleID offset.
class PathfindCellInfo
{
public:
	ICoord2D m_pos;									// +0x00 the cell's coordinates (DoXfer transfers them first)
	PathfindCellInfo *m_pathParent;					// +0x08 (Zero Hour's m_pathParent; SetParentCell stores the parent cell's info)
	Waypoint *m_waypoint;							// +0x0C the waypoint link the search reached the cell by
	UnsignedShort m_totalCost;						// +0x10 (Zero Hour's m_totalCost)
	UnsignedShort m_costSoFar;						// +0x12 (Zero Hour's m_costSoFar)
	PathfindCellObjectLink *m_objectLists[5];		// +0x14 five object lists (Zero Hour keeps goal and position unit IDs here)
	ObjectID m_obstacleID;							// +0x28
	// The flag word after the obstacle ID: SetOpen sets and clears bit 3; PutOnClosedList tests and
	// sets bit 4 and RemoveFromClosedList clears it. Zero Hour has the same pair one bit higher.
	UnsignedInt m_flag0 : 1;						// +0x2C bit 0
	UnsignedInt m_flag1 : 1;						// +0x2C bit 1
	UnsignedInt m_flag2 : 1;						// +0x2C bit 2 (DoXfer transfers bits 0..4 one by one)
	UnsignedInt m_open : 1;							// +0x2C bit 3
	UnsignedInt m_closed : 1;						// +0x2C bit 4
	UnsignedInt m_unkBits5 : 27;					// +0x2C bits 5..31
	PathfindCell *m_cell;							// +0x30 the cell using this block (ReleaseClosedList hands it to ReleaseInfo)
	PathfindCellInfo *m_nextFree;					// +0x34
	PathfindCellInfo **m_listHead;					// +0x38 (the list head slot that links this block)

	static PathfindCellInfo *s_freeList;			// the pool's free list head

	PathfindCellInfo();
	void ReleaseInto(PathfindCellInfo **head);

private:
	friend class PathfindCell;
	void bfmeLinkInto(PathfindCellInfo **head);
	void bfmeUnlink();
};

class PathfindCell
{
public:
	// Cell types (Zero Hour's values; IS_IMPASSABLE 0x002E7569 takes the enum,
	// IsObstaclePresent 0x002E6C23 tests CELL_OBSTACLE, the fling walk 0x002E85AD
	// stops on CELL_CLIFF, CELL_OBSTACLE and CELL_BRIDGE_IMPASSABLE).
	enum CellType
	{
		CELL_CLEAR = 0x00,
		CELL_WATER = 0x01,
		CELL_CLIFF = 0x02,
		CELL_RUBBLE = 0x03,
		CELL_OBSTACLE = 0x04,
		CELL_BRIDGE_IMPASSABLE = 0x05,
		CELL_IMPASSABLE = 0x06,
		CELL_WATER_7 = 0x07,			// BFME 2 only: IsWaterCell 0x002E9897 counts it with CELL_WATER (no name yet)
		CELL_WALL_EDGE = 0x08
	};

	~PathfindCell();

	UnsignedInt getType() const { return m_type; }
	UnsignedInt getLayer() const { return m_layer; }
	Bool getPinched() const { return m_pinched; }
	Bool getFlag17() const { return m_flag17; }
	Bool getFlag18() const { return m_flag18; }
	Bool getFlag21() const { return m_flag21; }
	Bool getFlag22() const { return m_flag22; }
	Bool getFlag23() const { return m_flag23; }
	ObjectID getObstacleID() const { return m_info ? m_info->m_obstacleID : INVALID_ID; }
	// Whether the first, fourth and fifth object lists hold an object (the debug icons show each in its own colour).
	Bool hasObjectsInList0() const { return m_info ? m_info->m_objectLists[0] != NULL : false; }
	Bool hasObjectsInList3() const { return m_info ? m_info->m_objectLists[3] != NULL : false; }
	Bool hasObjectsInList4() const { return m_info ? m_info->m_objectLists[4] != NULL : false; }
	Int get() const;								// whether the cell is on the open list (Zero Hour's getOpen)
	Int rva002E6B06();								// whether the cell is on the closed list (Zero Hour's getClosed)
	Bool IsObstaclePresent(ObjectID objID) const;			// 0x002E6C23 (Zero Hour's isObstaclePresent)
	Bool rva0052DB11(Int objID);							// (map placeholder name) whether a unit other than the object stands and is bound in the cell
	Bool rva0052DB73(Int objID);							// (map placeholder name) whether every goal in the cell is the object's own
	Bool SetType_Dirty(Int type);
	Bool setLayer(Int layer);
	Bool setConnectLayer(Int layer);
	Bool addObstacle(const Object *obj, Bool impassable, ICoord2D *cellPos);
	Bool removeObstacle(const Object *obj);
	void setPinched(Bool pinched);							// 0x0052E0FC
	Bool rva0052E001(Bool set);
	Bool setFlag18(Bool set);
	Bool rva0052E0A1(Int grade);
	void setFlag21(Bool set);
	Bool setFlag22(Bool set);
	Bool setFlag23(Bool set);								// 0x0052E0CE (provisional name): false when bit 23 already equals `set`
	PathfindCell();											// 0x0052DFF2
	void setZone(Short zone);								// 0x003664F4 (provisional name): stores the 16-bit field at +0x08
	void rva0052DED3();										// 0x0052DED3, resets the cell then ReleaseInfo
	Bool StartPathfind(Int unused);
	void SetOpen(Bool open);
	void RemoveFromClosedList();
	void ReleaseInfo();										// 0x0052DE5B
	void PutOnClosedList(PathfindCellInfo **head);
	static Int ReleaseClosedList(PathfindCellInfo *list);
	void DoXfer(Xfer *xfer);								// 0x0052D84C
	Int CalcCostToHierGoal(PathfindCell *goal);			// 0x0052DC3F (Zero Hour's costToHierGoal)
	Bool rva0052DB4D(Int value);								// (map placeholder name) whether an object in the third list holds value at +0x74
	void SetParentCell(PathfindCell *parent);				// the parent's info becomes the info's path parent
	Int getXIndex() const { return m_info->m_pos.x; }
	Int getYIndex() const { return m_info->m_pos.y; }
	PathfindCell *getParentCell() const { return m_info ? (m_info->m_pathParent ? m_info->m_pathParent->m_cell : NULL) : NULL; }

	PathfindCellInfo *m_info;						// +0x00
	Waypoint *m_unk0x04;							// +0x04 the waypoint PrependCells puts ahead of the cell's own path portals
	UnsignedShort m_unk0x08;						// +0x08
	UnsignedShort m_unk0x0A;						// +0x0A
	union
	{
		struct
		{
			UnsignedInt m_type : 4;							// +0x0C bits 0..3
			UnsignedInt m_layer : 6;						// +0x0C bits 4..9, the cell's PathfindLayerEnum: 0x0052DED3 resets it to 1 (ground), 0x002E8251 compares (word & 0x3F0) with 0x10, 0x002E7ED6 and 0x002ED01E read (word >> 4) & 0x3F
			UnsignedInt m_unkBits10 : 6;					// +0x0C bits 10..15 (0x0052DED3 clears them with the layer in one dword op)
			UnsignedInt m_pinched : 1;						// +0x0C bit 16
			UnsignedInt m_unkBits17 : 6;					// +0x0C bits 17..22
			UnsignedInt m_flag23 : 1;						// +0x0C bit 23 (setFlag23 0x0052E0CE)
			UnsignedInt m_unkBits24 : 8;					// +0x0C bits 24..31
		};
		struct
		{
			UnsignedInt m_typeBits : 4;
			UnsignedInt m_layerBits : 6;
			UnsignedInt m_connectLayer : 6;
			UnsignedInt m_pinchedBit : 1;
			UnsignedInt m_flag17 : 1;
			UnsignedInt m_flag18 : 1;
			UnsignedInt m_slopeGrade : 2;
			UnsignedInt m_flag21 : 1;
			UnsignedInt m_flag22 : 1;
			UnsignedInt m_flag23Bit : 1;
			UnsignedInt m_highBits : 8;
		};
	};
};

typedef char PathfindCellSize[(sizeof(PathfindCell) == 0x10) ? 1 : -1];

#endif
