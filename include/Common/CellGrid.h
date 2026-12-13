// CellGrid.h: the per-player cell grid the victory system keeps two of (VictorySystem::m_grids).
// Target facts: the header holds two index words, the cell count, two real extents and the cell array pointer at +0x14;
// each cell is 0xA8 bytes: two runs of twenty reals followed by two words. The ledger names the save-game transfer and
// the post-load refresh under CellGrid.
#pragma once
#ifndef BFME2_CELLGRID_H
#define BFME2_CELLGRID_H

#include "Common/GameType.h"

class Xfer;

struct CellGridCell
{
    void clear();
    void decay(Real scale, Real subtract);
    void xfer(Xfer *xfer);
	Real m_first[20];	// 0x00
	Real m_second[20];	// 0x50
	UnsignedInt m_firstCount;	// 0xA0
	UnsignedInt m_secondCount;	// 0xA4
};

class CellGrid
{
public:
	Int rva0056C16D();
	Bool rva0056C50E(Xfer *xfer);

	UnsignedInt m_column;	// 0x00
	UnsignedInt m_row;	// 0x04
	UnsignedInt m_cellCount;	// 0x08
	Real m_cellWidth;	// 0x0C
	Real m_cellHeight;	// 0x10
	CellGridCell *m_cells;	// 0x14
};

#endif
