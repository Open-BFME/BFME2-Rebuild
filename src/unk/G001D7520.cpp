// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001D7520 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x001D7520 size=55 name=_MMXReconIntra evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001D7560 size=75 name=_MmxReconInter evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001D75B0 size=110 name=_MmxReconInterHalfPixel2 evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001D7620 size=3 name=_ClearMmx evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include <mmintrin.h>

void __cdecl ClearMmx()
{
    _mm_empty();
}

// FUNCTION: BFME2 0x001D7630 size=110 name=_CopyBlockMMX evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001D76A0 size=51 name=_Copy12x12_MMX evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001D76E0 size=84 name=_AverageBlock_MMX evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001D7740 size=53 name=_UnpackBlock_MMX evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001D7780 size=66 name=_SubtractBlock_MMX evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001D77D0 size=66 name=_ReconBlock_MMX evidence=N:ledger tier=B hypothesis:mm1-gap-unit
