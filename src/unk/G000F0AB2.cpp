// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000F0AB2 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/W3DShadowGeometry.h"
#include "GameClient/W3DVolumetricShadow.h"

// FUNCTION: BFME2 0x000F0AB2 size=37 name=?rva000F0AB2@W3DVolumetricShadowManager@@QAEXXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
void W3DVolumetricShadowManager::rva000F0AB2(void)
{
	W3DVolumetricShadow *next = m_shadowList;
	m_shadowList = 0;
	W3DVolumetricShadow *shadow;
	while ((shadow = next) != 0)
	{
		next = shadow->m_next;
		shadow->m_next = 0;
		::delete shadow;
	}
}
// FUNCTION: BFME2 0x000F0AD7 size=16 name=?h00040601@GenAlpha@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000F0AE7 size=16 name=?h000053B7@GenAlpha@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
