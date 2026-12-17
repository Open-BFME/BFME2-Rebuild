// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0056C50E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0056C50E size=520 name=?rva0056C50E@CellGrid@@QAE_NPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "Common/CellGrid.h"
#include "Common/VictorySystem.h"
#include "Common/Xfer.h"

Bool CellGrid::rva0056C50E(Xfer *xfer)
{
	Xfer::Version version(1, 1);
	*xfer == version;
	UnsignedInt cellCount = m_cellCount;
	Bool changed = false;
	if (xfer->IsLoading())
	{
		UnsignedInt column = m_column;
		UnsignedInt row = m_row;
		Real cellWidth = m_cellWidth;
		Real cellHeight = m_cellHeight;
		*xfer == column;
		*xfer == row;
		*xfer == cellCount;
		*xfer == cellWidth;
		*xfer == cellHeight;
		if (m_column != column || m_row != row || m_cellCount != cellCount || m_cellWidth != cellWidth || m_cellHeight != cellHeight)
			changed = true;
		else
			changed = false;
	}
	else
	{
		*xfer == m_column;
		*xfer == m_row;
		*xfer == m_cellCount;
		*xfer == m_cellWidth;
		*xfer == m_cellHeight;
	}
	if (changed)
	{
		for (UnsignedInt i = 0; i < cellCount; ++i)
		{
			for (Int j = 0; j < 20; ++j)
			{
				*xfer == m_cells->m_first[0];
				*xfer == m_cells->m_second[0];
			}
			*xfer == m_cells->m_firstCount;
			*xfer == m_cells->m_secondCount;
		}
	}
	else
	{
		for (UnsignedInt i = 0; i < m_cellCount; ++i)
		{
			for (Int j = 0; j < 20; ++j)
			{
				*xfer == m_cells[i].m_first[j];
				*xfer == m_cells[i].m_second[j];
			}
			*xfer == m_cells[i].m_firstCount;
			*xfer == m_cells[i].m_secondCount;
		}
		if (xfer->IsLoading())
			rva0056C16D();
	}
	return changed;
}
