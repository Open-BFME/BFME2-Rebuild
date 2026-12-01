// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004C2A35 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x004C2A35 size=53 name=?doSpecialPowerAtObject@DefectorSpecialPower@@UAEXPAVObject@@I@Z evidence=X:proven (vtable+own-this-calls) tier=B hypothesis:mm1-gap-unit
#include "GameLogic/Module/DefectorSpecialPower.h"
#include "GameLogic/Object.h"

void DefectorSpecialPower::doSpecialPowerAtObject(Object *objectToMakeDefector, unsigned int commandOptions)
{
	Object *self = getObject();
	if (self->isDisabled())
		return;

	if (objectToMakeDefector == NULL)
		return;

	if (self == NULL)
		return;

	SpecialPowerModule::doSpecialPowerAtObject(objectToMakeDefector, commandOptions);
}
