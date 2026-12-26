// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00261BFB name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/PartitionFilterRepulsor.h"
#include "GameLogic/PartitionFilterUnmannedObject.h"
#include "GameLogic/Object.h"
#include "Common/ThingTemplate.h"
#include "Common/DisabledTypes.h"

// FUNCTION: BFME2 0x00261BFB size=93 name=?allow@Rva00261BFBFilter@@UAE_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool PartitionFilterRepulsor::allow(Object *obj)
{
    const Object *source = m_obj;
    if (obj == source)
        return false;
    if (obj->testStatus(OBJECT_STATUS_REPULSOR))
        return true;

    if (obj->isEffectivelyDead())
        return false;
    if (source->getRelationship(obj) != ENEMIES)
        return false;
    if (!obj->isKindOf(KINDOF_STRUCTURE) && obj->isKindOf(KINDOF_INERT))
        return false;
    if (!obj->isAbleToAttack())
        return false;
    return true;
}

// FUNCTION: BFME2 0x00261C58 size=26 name=?allow@Rva00261C58Filter@@UAE_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool PartitionFilterUnmannedObject::allow(Object *obj)
{
    return obj->isDisabledByType(DISABLED_UNMANNED) == m_match;
}

// FUNCTION: BFME2 0x00261C72 size=23 name=?allow@Rva00261C72Filter@@UAE_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00261C89 size=120 name=?rva00261C89@ThingTemplate@@QAE_NXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00261D01 size=15 name=?allow@Rva00261D01Filter@@UAE_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00261D10 size=30 name=?addObject@Rva001DDBE0Holder@@QAE_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00261D2E size=519 name=?allow@Rva00261D2EFilter@@QAE_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00261F35 size=205 name=?allow@Rva00391667Filter@@UAE_NPAVObject@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
