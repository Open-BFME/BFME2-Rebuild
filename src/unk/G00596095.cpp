// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00596095 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include "GameLogic/Object.h"
#include "Common/ThingTemplate.h"

Bool rva004884B7(Object *object);

// FUNCTION: BFME2 0x00596095 size=44 name=?Rva00596095Get@@YGHPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int __stdcall Rva00596095Get(void *object)
{
    const Object *unit = static_cast<Object *>(object);
    return !unit->isKindOf(KINDOF_UNATTACKABLE) && !unit->isKindOf(KINDOF_STRUCTURE) && unit->isKindOf(KINDOF_SHIP);
}

// FUNCTION: BFME2 0x005960C1 size=31 name=?rva005960C1@Rva0025C061@@QAE_NPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005960E0 size=31 name=?rva005960E0@AIStatBase@@QAE_NPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005960FF size=76 name=?Rva005960FFGet@@YGHPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int __stdcall Rva005960FFGet(void *object)
{
    Object *unit = static_cast<Object *>(object);
    return !unit->isKindOf(KINDOF_UNATTACKABLE) && !unit->isKindOf(KINDOF_STRUCTURE)
        && !unit->isKindOf(KINDOF_IMMOBILE) && !unit->isKindOf(KINDOF_SHIP)
        && (unit->isKindOf(KINDOF_CAN_ATTACK) || unit->isKindOf(KINDOF_HERO)
            || (unit->isKindOf(KINDOF_DOZER) && !rva004884B7(unit)));
}

// FUNCTION: BFME2 0x0059614B size=139 name=?UnRegister@AIUnitStats@@QAE_NPAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
