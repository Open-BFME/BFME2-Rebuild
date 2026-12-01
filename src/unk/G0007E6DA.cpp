#include "Common/Rva0007E6DASarAvgField.h"
#include "GameClient/WaterRenderBox.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0007E6DA name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0007E6DA size=10 name=?get@Rva0007E6DASarAvgField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva0007E6DASarAvgField::get() const
{
	return m_end - m_begin;
}
// FUNCTION: BFME2 0x0007E6F6 size=231 name=?rva0007E6F6@Rva0007E6F6@@QAEABUWaterRenderBox@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
const WaterRenderBox &Rva0007E6F6::rva0007E6F6()
{
	if (!m_isBoxValid)
	{
		Region2D region;
		m_source->rva0007E02A(&region);
		const Real minZ = m_source->getSurfaceHeight();
		Vector3 minCorner;
		minCorner.X = region.lo.x;
		minCorner.Y = region.lo.y;
		const Real maxZ = m_source->getSurfaceHeight();
		minCorner.Z = minZ;
		Vector3 maxCorner(region.hi.x, region.hi.y, maxZ);
		m_box.Center = (maxCorner + minCorner) * 0.5f;
		m_box.Extent = (maxCorner - minCorner) * 0.5f;
		m_isBoxValid = true;
	}
	return m_box;
}
