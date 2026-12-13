// cl: /O2 /G6
#include "Apt/AptNativeHash.h"
#include "Apt/AptValue.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0070A5D0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0070A5D0 size=24 name=?Unset__Proto__@AptNativeHash@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptNativeHash::Unset__Proto__()
{
    if (mp__proto__) {
        mp__proto__->Release();
        mp__proto__ = 0;
    }
}

// FUNCTION: BFME2 0x0070A5F0 size=24 name=?UnsetPrototype@AptNativeHash@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptNativeHash::UnsetPrototype()
{
    if (mpPrototype) {
        mpPrototype->Release();
        mpPrototype = 0;
    }
}
