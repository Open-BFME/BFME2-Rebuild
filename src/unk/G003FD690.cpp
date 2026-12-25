// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003FD690 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/LivingWorldAnimObject.h"
#include "GameClient/LivingWorldVisual.h"

// FUNCTION: BFME2 0x003FD690 size=45 name=?rva003FD690@Rva003FD690@@QAEXPBUCoord@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void LivingWorldAnimObject::rva003FD690(const Coord3D *position)
{
	m_position = *position;
	if (m_visual != NULL)
	{
		m_visual->setPositionInternal(*position);
		m_visual->startFade();
	}
}
