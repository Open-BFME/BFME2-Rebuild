// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0030E67C name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <math.h>
#include "WWMath/FloatToLong.h"
#include "GameClient/SmoothCameraHeightField.h"

// FUNCTION: BFME2 0x0030E67C size=340 name=?getHeight@SmoothCameraHeightField@@QAEMMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Real SmoothCameraHeightField::getHeight(Real x, Real y)
{
	if (!m_initialized)
		return 0.0f;

	Real offset = (Real)m_borderSize * 10.0f;
	Real invCell = 1.0f / m_cellSize;
	x = (offset + x) * invCell;
	y = (offset + y) * invCell;

	Real flooredX = floor(x);
	Int ix = Float_To_Long(flooredX);
	Real flooredY = floor(y);
	Int iy = Float_To_Long(flooredY);
	Real fx = x - (Real)ix;
	Real fy = y - (Real)iy;

	if (ix < 0)
		ix = 0;
	if (iy < 0)
		iy = 0;
	if (ix > m_width - 1)
		ix = m_width - 1;
	if (iy > m_height - 1)
		iy = m_height - 1;

	if (ix > m_width - 2 || iy > m_height - 2)
		return m_heights[iy * m_width + ix];

	Int index = iy * m_width + ix;
	Real a = m_heights[index];
	Real d = m_heights[index + m_width + 1];
	Real c;
	Real result;
	if (fy > fx)
	{
		c = m_heights[index + m_width];
		result = (a - c) * (1.0f - fy) + (d - c) * fx + c;
	}
	else
	{
		c = m_heights[index + 1];
		result = (a - c) * (1.0f - fx) + (d - c) * fy + c;
	}
	return result;
}
// FUNCTION: BFME2 0x0030E8DF size=44 name=?clear@SmoothCameraHeightField@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void SmoothCameraHeightField::clear()
{
	m_width = 0;
	m_height = 0;
	m_borderSize = 0;
	m_cellSize = 1.0f;
	m_heights.clear();
	m_initialized = false;
}
// FUNCTION: BFME2 0x0030E910 size=63 name=?resize@SmoothCameraHeightSamples@@QAEXIM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030E94F size=18 name=?resize@RvaVector@@QAEXI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030E961 size=788 name=?Initialize@SmoothCameraHeightField@@QAEXPBGHHHH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030EC75 size=7 name=?get@Rva0030EC75ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030EC7C size=7 name=?get@Rva0030EC7CByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030ECBD size=7 name=?get@Rva0030ECBDDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030ECC4 size=18 name=?selectionPriority@@YAHPBVObject@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
