// TerrainResourceManager.h: the grid of terrain cells that objects claim,
// named by its retail snapshot string. GameLogic+0x170 points at one. SIZE 0x44.
// Target facts: GameLogic::init allocates 0x44 bytes for it. Its vtable
// follows Snapshot's order: deleting destructor, loadPostProcess,
// GetSnapshotName ("TerrainResourceManager"), xfer.
#pragma once
#ifndef BFME2_TERRAINRESOURCEMANAGER_H
#define BFME2_TERRAINRESOURCEMANAGER_H

#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "Common/Region3D.h"
#include <list>
#include <vector>

class Xfer;
class Object;
class TerrainGridListener;

// One object registered as a claimant. SIZE 0xC.
struct TerrainClaimant
{
	ObjectID m_objectID;					// +0x0
	Real m_radius;							// +0x4
	Bool m_08;								// +0x8
	Bool m_09;								// +0x9
};

// Told about each registered claimant enumerateRegisteredClaimants passes.
class Cb00359D42
{
public:
	virtual void onClaimant(ObjectID objectID, Real radius, Bool flag) = 0;
};

// One claim on a cell. SIZE 0x8.
struct TerrainCellClaim
{
	Int m_playerIndex;						// +0x0
	ObjectID m_objectID;					// +0x4
};

// One cell of the grid. SIZE 0x10.
class TerrainCell
{
public:
	std::vector<TerrainCellClaim> m_claims;	// +0x0
	Int m_state;							// +0xC 0 free, 1 blocked, 2 claimed per player, 3 claimed by one object
};

// The listeners told when the grid changes. SIZE 0x10.
class Rva00359BE8List
{
public:
	std::vector<TerrainGridListener *> m_listeners;	// +0x0
	Int m_0C;								// +0xC the constructor sets -1
};

class TerrainResourceManager : public Snapshot
{
public:
	virtual ~TerrainResourceManager();

	UnsignedInt getCellClaimant(Int x, Int y, Int playerIndex);
	Bool isCellClaimable(Int x, Int y, Int objectID, Int otherObjectID, Bool force, Int playerIndex);
	void enumerateRegisteredClaimants(Int playerMask, Cb00359D42 *callback);
	void rva00359D99(Object *object, Real range);
	void rva00359E93(Object *object, Real radius, Bool a, Bool b);
	void tryToClaimCell(Int x, Int y, Int objectID, ObjectID claimant, Bool force, Int *claimed, Int *failed);

protected:
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

private:
	Rva00359BE8List m_listeners;			// +0x04
	std::list<TerrainClaimant> m_claimants;	// +0x14
	Real m_18;								// +0x18
	Region3D m_extent;						// +0x1C
	Int m_width;							// +0x34 cells across
	Int m_height;							// +0x38 cells down
	Real m_cellSize;						// +0x3C
	TerrainCell *m_cells;					// +0x40 m_width * m_height cells, row by row
};

// Visits one cell of a rectangle the manager walks. Each visitor's vtable has
// this one slot.
class TerrainCellVisitor
{
public:
	virtual void slot00(Int x, Int y) = 0;
};

// Counts the cells of a rectangle and how many of them are claimable. SIZE 0x1C.
class Rva0035986C : public TerrainCellVisitor
{
public:
	virtual void slot00(Int x, Int y);

	TerrainResourceManager *m_manager;		// +0x04
	Int m_objectID;							// +0x08 0x7ffff43 when the constructor's flag is set
	Int m_playerIndex;						// +0x0C
	Int m_visited;							// +0x10
	Int m_claimable;						// +0x14
	Bool m_force;							// +0x18
};

// Claims each cell of a rectangle for one object. SIZE 0x1C.
class Rva003598D3 : public TerrainCellVisitor
{
public:
	virtual void slot00(Int x, Int y);

	TerrainResourceManager *m_manager;		// +0x04
	Int m_objectID;							// +0x08
	ObjectID m_claimant;					// +0x0C
	Int m_claimed;							// +0x10
	Int m_failed;							// +0x14
	Bool m_force;							// +0x18
};

#endif
