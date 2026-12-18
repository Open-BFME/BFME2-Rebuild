// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0042FA01 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0042FA01 size=12 name=?setDragSelecting@BfmeSelectionTranslator@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "GameClient/SelectionXlat.h"

void SelectionTranslator::setDragSelecting()
{
	m_dragSelecting = false;
	m_unk0x06 = false;
	m_leftMouseButtonIsDown = false;
}
