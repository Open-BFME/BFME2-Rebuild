#pragma once

#include "Common/GameType.h"
#include "Common/PlayerList.h"
#include "Common/Region3D.h"

enum CellShroudStatus;
class CellAndObjectIntersection;
class PartitionData;
class ShroudManagerImpl;

// One cell of the shroud grid: the objects touching it and, per player, a looker count
// (0 is fogged, 0xFFFF is shrouded, anything else is clear) plus three counters.
class ShroudManagerCell
{
public:
	Int getPlayerStatus_Rva0073EA40(Int playerIndex);
	void adjustPlayerCounter008FC1F0(Int playerIndex, Int counterIndex, Int delta);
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

// Partial layout through the cell notification callback.
class ShroudManagerImpl
{
public:
	void RevealMapForPlayer(Int playerIndex);
	void RevealMapForPlayerPermanently(Int playerIndex);
	void notify();
	void setEnabled(Bool enabled);
	CellShroudStatus GetShroudStatusForPlayer(Int playerIndex, const Coord3D *position) const;
	Int GetLookerCount(Int playerIndex, const Coord3D *position) const;
	Int bfmeCellX(Real x) const;
	Int bfmeCellY(Real y) const;
	Int bfmeCellExtent(Real extent) const;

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
