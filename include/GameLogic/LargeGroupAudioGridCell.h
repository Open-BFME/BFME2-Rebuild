// LargeGroupAudioGridCell.h: one cell of the large-group audio placement grid.
//
// Target facts:
// - Cells are 0x48 bytes and live contiguously in the grid's cell vector.
// - +0x0C holds the eight overlapping neighbour cells (null at the map edge).
// - +0x44 is a saturating 16-bit weight (addToWeight clamps at the maximum,
//   subtractFromWeight clamps at zero).
// - +0x47 packs a 4-bit lock count (low nibble, adjusted by
//   setOverlappedLocking on the cell and its neighbours) and a 4-bit count of
//   missing neighbours (high nibble, recomputed by initOverlappingCells).
#pragma once
#ifndef BFME2_LARGEGROUPAUDIOGRIDCELL_H
#define BFME2_LARGEGROUPAUDIOGRIDCELL_H

#include "Common/GameType.h"

// SIZE 0x48
class LargeGroupAudioGridCell
{
public:
	enum { NUM_OVERLAPPING_CELLS = 8 };

	void initOverlappingCells(LargeGroupAudioGridCell **cells);
	void subtractFromWeight(UnsignedShort weight);
	void setOverlappedLocking(Bool lock);
	void addToWeight(UnsignedShort weight);

private:
	Int m_unknown00[3];																		// 0x00
	LargeGroupAudioGridCell *m_overlappingCells[NUM_OVERLAPPING_CELLS];						// 0x0C
	Int m_unknown2C[6];																		// 0x2C
	UnsignedShort m_weight;																	// 0x44
	UnsignedByte m_unknown46;																// 0x46
	UnsignedByte m_lockCount : 4;															// 0x47
	UnsignedByte m_missingNeighbors : 4;													// 0x47
};

#endif // BFME2_LARGEGROUPAUDIOGRIDCELL_H
