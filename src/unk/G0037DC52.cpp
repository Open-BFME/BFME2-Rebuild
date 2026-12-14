// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0037DC52 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/CarryoverUnit.h"
#include "Common/ThingFactory.h"
// FUNCTION: BFME2 0x0037DC52 size=16 name=?GetThingTemplate@CarryoverUnit@@QAEPAXXZ evidence=X:proven (wb-assert|wb-file) tier=B hypothesis:mm1-gap-unit
void *CarryoverUnit::GetThingTemplate()
{
	const ThingTemplate *thingTemplate = TheThingFactory->findTemplate(m_unitTemplateName);
	return const_cast<ThingTemplate *>(thingTemplate);
}
