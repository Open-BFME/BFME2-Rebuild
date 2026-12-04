#pragma once

#include "Common/Region3D.h"

enum CellShroudStatus;

// Partial layout through the world-to-cell scale.
class ShroudManagerImpl
{
public:
	void RevealMapForPlayer(Int playerIndex);
	void RevealMapForPlayerPermanently(Int playerIndex);
	void notify();
	CellShroudStatus GetShroudStatusForPlayer(Int playerIndex, const Coord3D *position) const;
	Int bfmeCellX(Real x) const;
	Int bfmeCellY(Real y) const;
	Int bfmeCellExtent(Real extent) const;

private:
	Int m_mode;
	Region3D m_region;
	Real m_cellSize;
	Real m_inverseCellSize;
};
