// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003308F6 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x003308F6 size=159 name=?setOpacity@Shadow@@QAEXH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00330995 size=162 name=?setColor@Shadow@@QAEXH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00330A37 size=103 name=?rva00330A37@Rva00330A37@@QAEXIIHIHIIH@Z evidence=X:fix (0x330A37 parameter types) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00330AAE size=16 name=?rva00330AAE@Rva00330AAE@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

#include "WW3D2/Shadow.h"

static const Int ShadowAlphaDecalMask = 0x1420;
static const Int ShadowAdditiveDecalMask = 0x0840;

void Shadow::setColor(Int color)
{
	m_color = color & 0x00ffffff;
	if (m_type & ShadowAlphaDecalMask)
	{
		m_diffuse = m_color | (m_opacity << 24);
	}
	else if (m_type & ShadowAdditiveDecalMask)
	{
		Real scale = (Real)(UnsignedInt)m_opacity / 255.0f;
		m_diffuse = (Int)((Real)((color >> 16) & 0xff) * scale) << 8
		          | (Int)((Real)((color >> 8) & 0xff) * scale);
		m_diffuse = m_diffuse << 8 | (Int)((Real)(color & 0xff) * scale);
	}
}
