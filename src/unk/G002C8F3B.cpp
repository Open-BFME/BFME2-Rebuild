// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002C8F3B name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/INI.h"
#include "Common/Veterancy.h"
class FXList;
class ParticleSystemTemplate;

// FUNCTION: BFME2 0x002C8F3B size=13 name=?set@Rva002C8F3BByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002C8F48 size=7 name=?get@Rva002C8F48DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002C8F4F size=7 name=?get@Rva002C8F4FFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002C8F56 size=66 name=?parsePerVetLevelFXList@@YAXPAVINI@@PAX1PBX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void parsePerVetLevelFXList(INI *ini, void *instance, void *store, const void *userData)
{
    const FXList **slots = static_cast<const FXList **>(store);
    int level = ini->scanIndexList(ini->getNextToken(), TheVeterancyNames);
    const FXList *value = 0;
    INI::parseFXList(ini, 0, &value, 0);
    slots[level] = value;
}
// FUNCTION: BFME2 0x002C8F98 size=40 name=?parseAllVetLevelsFXList@@YAXPAVINI@@PAX1PBX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void parseAllVetLevelsFXList(INI *ini, void *instance, void *store, const void *userData)
{
    const FXList **slots = static_cast<const FXList **>(store);
    const FXList *value = 0;
    INI::parseFXList(ini, 0, &value, 0);
    for (int i = LEVEL_REGULAR; i <= LEVEL_HEROIC; ++i)
        slots[i] = value;
}
// FUNCTION: BFME2 0x002C8FC0 size=66 name=?parsePerVetLevelPSys@@YAXPAVINI@@PAX1PBX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void parsePerVetLevelPSys(INI *ini, void *instance, void *store, const void *userData)
{
    const ParticleSystemTemplate **slots = static_cast<const ParticleSystemTemplate **>(store);
    int level = ini->scanIndexList(ini->getNextToken(), TheVeterancyNames);
    const ParticleSystemTemplate *value = 0;
    INI::parseParticleSystemTemplate(ini, 0, &value, 0);
    slots[level] = value;
}
// FUNCTION: BFME2 0x002C9002 size=40 name=?parseAllVetLevelsPSys@@YAXPAVINI@@PAX1PBX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void parseAllVetLevelsPSys(INI *ini, void *instance, void *store, const void *userData)
{
    const ParticleSystemTemplate **slots = static_cast<const ParticleSystemTemplate **>(store);
    const ParticleSystemTemplate *value = 0;
    INI::parseParticleSystemTemplate(ini, 0, &value, 0);
    for (int i = LEVEL_REGULAR; i <= LEVEL_HEROIC; ++i)
        slots[i] = value;
}
