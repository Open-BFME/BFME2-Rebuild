// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0006607A name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <math.h>
#include <vector>
// FUNCTION: BFME2 0x0006607A size=17 name=?rva0006607A@@YAMM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0006608B size=14 name=??B_Bit_reference@_STL@@QBE_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00066099 size=25 name=??4_Bit_reference@_STL@@QAEAAU01@_N@Z evidence=L:vendored=stlport-4.5.3 tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000660B2 size=23 name=??4_Bit_reference@_STL@@QAEAAU01@ABU01@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000660C9 size=22 name=?_M_bump_up@_Bit_iterator_base@_STL@@QAEXXZ evidence=L:vendored=stlport-4.5.3 tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000660DF size=24 name=?_M_bump_down@_Bit_iterator_base@_STL@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000660F7 size=36 name=?_M_advance@_Bit_iterator_base@_STL@@QAEXH@Z evidence=L:vendored=stlport-4.5.3 tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0006611B size=23 name=?_M_subtract@_Bit_iterator_base@_STL@@QBEHABU12@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00066132 size=29 name=??9_STL@@YA_NABU_Bit_iterator_base@0@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

// Keeps the out-of-line copies of the bit-reference and bit-iterator helpers alive in this unit.
bool InstantiateBitHelpers(_STL::_Bit_reference &a, _STL::_Bit_reference &b, _STL::_Bit_iterator_base &i, _STL::_Bit_iterator_base &j)
{
    a = b;
    i._M_bump_up();
    i._M_bump_down();
    i._M_advance(3);
    return bool(a) && i._M_subtract(j) && i != j;
}

float TanFloat(float x)
{
    return (float)tan((double)x);
}
