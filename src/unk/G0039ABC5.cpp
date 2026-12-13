// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0039ABC5 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/CastleBehaviorModuleData.h"
#include "Common/INI.h"

extern const FieldParse s_behaviorModuleDataFieldParse[];
extern const FieldParse s_castleBehaviorModuleDataFieldParse[];

// FUNCTION: BFME2 0x0039ABC5 size=33 name=?buildFieldParse@CastleBehaviorModuleData@@SAXAAVMultiIniFieldParse@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void CastleBehaviorModuleData::buildFieldParse(MultiIniFieldParse &parse)
{
	parse.add(s_behaviorModuleDataFieldParse, 0);
	parse.add(s_castleBehaviorModuleDataFieldParse, 0);
}

// FUNCTION: BFME2 0x0039ABE6 size=5 name=?disable@Rva0039ABE6ZeroSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0039ABEB size=7 name=?get@Rva0039ABEBFloatChaseField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0039ABF2 size=13 name=?rva0039ABF2@Rva0039165D@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
