// cl: /O2 /G6 /MD
#include "Apt/AptNativeHash.h"
#include "Apt/AptValue.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G006DB340 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x006DB340 size=10 name=?get@Rva006DB340ShrNAndField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006DB350 size=38 name=?Set__Proto__@AptNativeHash@@QAEXQAVAptValue@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptNativeHash::Set__Proto__(AptValue *const value)
{
    if (value)
        value->AddRef();
    if (mp__proto__)
        mp__proto__->Release();
    mp__proto__ = value;
}

// FUNCTION: BFME2 0x006DB380 size=38 name=?SetPrototype@AptNativeHash@@QAEXQAVAptValue@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptNativeHash::SetPrototype(AptValue *const value)
{
    if (value)
        value->AddRef();
    if (mpPrototype)
        mpPrototype->Release();
    mpPrototype = value;
}

// FUNCTION: BFME2 0x006DB3B0 size=10 name=?get@Rva006DB3B0ShrNAndField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
