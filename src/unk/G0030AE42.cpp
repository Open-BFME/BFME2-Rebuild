// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0030AE42 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/AreaPolygon.h"
#include "WWMath/Matrix3D.h"
// FUNCTION: BFME2 0x0030AE42 size=100 name=?rva0030AE42@Rva00985E4@@UAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030AEA6 size=16 name=?vfunc_0x24@Rva00985E4@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030AFFB size=81 name=?parseFireDefinition@@YAXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030B055 size=37 name=?rva0030B055@Rva0030B055@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030B07A size=41 name=?vfunc_0x04@Rva0007517F@@UAEXXZ evidence=X:map request (free_in_slots) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030B0A3 size=64 name=?print@Rva0030B0A3@@UAEXPBD@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030B135 size=114 name=?rva0030B135@AreaPolygonBase@@QAEXPBUBfmePod8@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void AreaPolygonBase::rva0030B135(const Rva0030B72CPoint *offset)
{
	BfmeE8 *end = m_points.end();
	for (BfmeE8 *point = m_points.begin(); point != end; ++point)
	{
		point->x += offset->x;
		point->y += offset->y;
	}
	if (!m_boundsDirty)
	{
		Real *lowerX = &m_bounds.lo.x;
		Real *lowerY = &m_bounds.lo.y;
		Real *upperX = &m_bounds.hi.x;
		*lowerX = *lowerX + offset->x;
		*lowerY = *lowerY + offset->y;
		*upperX = *upperX + offset->x;
		m_bounds.hi.y += offset->y;
	}
}

// FUNCTION: BFME2 0x0030B1A7 size=139 name=?rva0030B1A7@AreaPolygonBase@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void AreaPolygonBase::rva0030B1A7(Real factor)
{
	BfmeE8 *end = m_points.end();
	for (BfmeE8 *point = m_points.begin(); point != end; ++point)
	{
		point->x *= factor;
		point->y *= factor;
	}
	if (!m_boundsDirty)
	{
		m_bounds.lo.x *= factor;
		m_bounds.lo.y *= factor;
		m_bounds.hi.x *= factor;
		m_bounds.hi.y *= factor;
		m_unk0x1C *= factor;
		m_radius *= factor;
	}
}

// FUNCTION: BFME2 0x0030B232 size=132 name=?rva0030B232@AreaPolygonBase@@QAEXABVMatrix3D@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void AreaPolygonBase::rva0030B232(const Matrix3D &transform)
{
	BfmeE8 *end = m_points.end();
	for (BfmeE8 *point = m_points.begin(); point != end; ++point)
	{
		Vector3 v(point->x, point->y, 0.0f);
		Matrix3D::Transform_Vector(transform, v, &v);
		point->x = v.X;
		point->y = v.Y;
	}
	m_boundsDirty = true;
}
