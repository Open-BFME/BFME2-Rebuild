#pragma once

#include "Common/GameType.h"
#include "Common/PlayerList.h"
#include "Common/Region3D.h"

enum CellShroudStatus;
enum ObjectShroudStatus;
class CellAndObjectIntersection;
class PartitionData;
class ShroudManagerImpl;

// One cell of the shroud grid: the objects touching it and, per player, a looker count
// (0 is fogged, 0xFFFF is shrouded, anything else is clear) plus three counters.
class ShroudManagerCell
{
public:
	ShroudManagerCell();
	Int getPlayerStatus_Rva0073EA40(Int playerIndex);
	void adjustPlayerCounter008FC1F0(Int playerIndex, Int counterIndex, Int delta);
	void AddLooker(ShroudManagerImpl *manager, Int playerIndex);
	void updatePlayerCells008FC3B0(ShroudManagerImpl *manager, Int playerIndex);
	void ShroudIfFogged(ShroudManagerImpl *manager, Int playerIndex);
	CellShroudStatus getShroudStatus(Int playerIndex) const;

private:
	friend class ShroudManagerImpl;

	struct PlayerCounts
	{
		UnsignedShort lookers;
		UnsignedShort counters[3];
	};

	CellAndObjectIntersection *m_firstIntersection;
	PlayerCounts m_players[MAX_PLAYER_COUNT];
	UnsignedInt m_unrecovered;
};

typedef char ShroudManagerCellSize[(sizeof(ShroudManagerCell) == 0xA8) ? 1 : -1];

// The shape of an object's geometry as the shroud manager sizes it: the kind (0 sphere, 1 cylinder, 2 box)
// and the radii; the box's footprint is its diagonal.
class BfmeShapeEU
{
public:
	Int m_type;
	Real m_height;
	Real m_majorRadius;
	Real m_minorRadius;
};

// Adds a delta to one of the three per-player cell counters, for every player in the mask, across one row
// span of cells; the circle rasterizer calls it once per row it covers.
class Rva0073BBE0
{
public:
	Rva0073BBE0(ShroudManagerImpl *manager, UnsignedInt playerMask, Int counterIndex, Int delta)
		: m_manager(manager), m_playerMask(playerMask), m_counterIndex(counterIndex), m_delta(delta) {}

	char rva0073BBE0(Int left, Int right, Int row);

	ShroudManagerImpl *m_manager;
	UnsignedInt m_playerMask;
	Int m_counterIndex;
	Int m_delta;
};

// Partial layout through the cell notification callback.
class ShroudManagerImpl
{
public:
	void RevealMapForPlayer(Int playerIndex);
	void RevealMapForPlayerPermanently(Int playerIndex);
	void notify();
	void setEnabled(Bool enabled);
	CellShroudStatus GetShroudStatusForPlayer(Int playerIndex, Int cellX, Int cellY) const;
	CellShroudStatus GetShroudStatusForPlayer(Int playerIndex, const Coord3D *position) const;
	ObjectShroudStatus GetPropShroudStatusForPlayer(Int playerIndex, const Coord3D *position) const;
	Int GetLookerCount(Int playerIndex, const Coord3D *position) const;
	Int bfmeCellX(Real x) const;
	Int bfmeCellY(Real y) const;
	Int bfmeCellExtent(Real extent) const;
	Int bfmeStepsEU(const BfmeShapeEU *shape);
	void rva0073CE90(Int cellX, Int cellY, Int radius, Int counterIndex, Int delta, Int playerMask);

private:
	friend class ShroudManagerCell;
	ShroudManagerCell *elementAtByCoord_Rva0073A1D0(Real x, Real y) const;

	Int m_mode;
	Region3D m_region;
	Real m_cellSize;
	Real m_inverseCellSize;
	Int m_cellsWide;
	Int m_cellsHigh;
	ShroudManagerCell *m_cells;
	PartitionData *m_objects;
	Byte m_unrecovered[0x30];
	Int m_notifyPlayer;
	Bool m_fogEnabled;
	void (*m_notifyCell)(Int cellX, Int cellY, Int status);
};

typedef char ShroudManagerImplSize[(sizeof(ShroudManagerImpl) == 0x70) ? 1 : -1];
