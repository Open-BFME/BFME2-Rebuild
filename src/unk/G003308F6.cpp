// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003308F6 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WW3D2/Shadow.h"
// FUNCTION: BFME2 0x003308F6 size=159 name=?setOpacity@Shadow@@QAEXH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void Shadow::setOpacity(Int value)
{
	m_opacity = value;

	if (m_type & 0x1420)	// alpha-decal kinds
	{
		m_diffuse = (m_color & 0x00ffffff) + (value << 24);
	}
	else
	{
		if (m_type & 0x840)	// additive-decal kinds
		{
			Real fvalue = (Real)(UnsignedInt)m_opacity / 255.0f;
			m_diffuse = (Int)((((UnsignedInt)m_color >> 16) & 0xff) * fvalue) << 16 | (Int)((((UnsignedInt)m_color >> 8) & 0xff) * fvalue) << 8 | (Int)(((UnsignedInt)m_color & 0xff) * fvalue);
		}
	}
}
// FUNCTION: BFME2 0x00330995 size=162 name=?setColor@Shadow@@QAEXH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void Shadow::setColor(Int value)
{
	m_color = value & 0x00ffffff;	// filter out alpha

	if (m_type & 0x1420)	// alpha-decal kinds
	{
		m_diffuse = m_color | (m_opacity << 24);
	}
	else
	{
		if (m_type & 0x840)	// additive-decal kinds
		{
			Real fvalue = (Real)(UnsignedInt)m_opacity / 255.0f;
			m_diffuse = (Int)(((value >> 16) & 0xff) * fvalue) << 16 | (Int)(((value >> 8) & 0xff) * fvalue) << 8 | (Int)((value & 0xff) * fvalue);
		}
	}
}
// FUNCTION: BFME2 0x00330A37 size=103 name=?rva00330A37@Rva00330A37@@QAEXIIHIHIIH@Z evidence=X:fix (0x330A37 parameter types) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00330AAE size=16 name=?rva00330AAE@Rva00330AAE@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
