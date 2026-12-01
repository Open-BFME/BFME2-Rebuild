// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005C94C8 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005C94C8 size=258 name=?GetDisplayName@StrategicInGameUI@@YA?AVUnicodeString@@PAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C95CA size=34 name=?Rva005C95CAGet@@YA?AVUnicodeString@@PBVRva005E2338Elem@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C95EC size=24 name=?Rva005C95ECGet@@YA?AVUnicodeString@@PAVRva0020E89C@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "GameClient/GameText.h"

class StrategicElement;

UnicodeString GetBuildPlotName(const StrategicElement *)
{
    return TheGameText->fetch("STRATEGICHUD:BuildPlotName", 0);
}
