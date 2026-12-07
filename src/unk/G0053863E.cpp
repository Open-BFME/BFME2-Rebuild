// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0053863E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <vector>
#include "Common/QuadStrip2D.h"
#include "Common/AreaPolygon.h"

template <class T>
inline void swapValues(T &first, T &second)
{
	T temp = first;
	first = second;
	second = temp;
}

// FUNCTION: BFME2 0x0053863E size=35 name=?run@Rva0053863ESub@@QAE?AURegion2D@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Region2D Rva0053863ESub::run()
{
	if (m_boundsDirty)
		rva0053856F();
	return m_bounds;
}

// FUNCTION: BFME2 0x00538661 size=19 name=?rva00538661@Rva0053863ESub@@QAEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Real Rva0053863ESub::rva00538661()
{
	if (m_boundsDirty)
		rva0053856F();
	return m_radius;
}

// FUNCTION: BFME2 0x00538674 size=67 name=?run@Rva00538674Sub@@QAE?AURva0030B72CPoint@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

// FUNCTION: BFME2 0x005386B7 size=62 name=?rva005386B7@Rva005386B7@@QAEXPAU1@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva005386B7::rva005386B7(Rva005386B7 *other)
{
	m_quads.swap(other->m_quads);
	Rva0030B31ASwap(&m_bounds, &other->m_bounds);
	swapValues(m_radius, other->m_radius);
	swapValues(m_boundsDirty, other->m_boundsDirty);
}
