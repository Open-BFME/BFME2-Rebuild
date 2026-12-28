// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001F373A name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/RandomValue.h"

// FUNCTION: BFME2 0x001F373A size=10 name=?Rva001F373A@@YA_N_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool Rva001F373A(bool value) { return !value; }

// FUNCTION: BFME2 0x001F3744 size=42 name=?Rva001F3744IsZero@@YA_NPBUS001F3744@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool hasZeroRange(const GameClientRandomVariable &value)
{
    return value.m_low == 0.0f && value.m_high == 0.0f;
}
