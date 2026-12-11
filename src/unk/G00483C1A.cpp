// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00483C1A name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/INI/FieldParse.h"
#include "GameLogic/Module/ClearanceTestingSlowDeathBehaviorModuleData.h"

extern const FieldParse g_00C49CB0[];

// FUNCTION: BFME2 0x00483C1A size=27 name=?buildFieldParse@ClearanceTestingSlowDeathBehaviorModuleData@@SAXAAVMultiIniFieldParse@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void ClearanceTestingSlowDeathBehaviorModuleData::buildFieldParse(MultiIniFieldParse &parse)
{
	SlowDeathBehaviorModuleData::buildFieldParse(parse);
	parse.add(g_00C49CB0, 0);
}
