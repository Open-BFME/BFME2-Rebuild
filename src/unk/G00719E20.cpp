#include "WWMath/GridCullSystemClass.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00719E20 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00719E20 size=12 name=?First@GridListIterator@@QAEXPAVCullableClass@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
void (GridListIterator::*GridListIteratorFirst)(CullableClass *) = &GridListIterator::First;

// FUNCTION: BFME2 0x00719E30 size=17 name=?Next@GridListIterator@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00719E50 size=9 name=?Is_Done@GridListIterator@@QAE_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
bool (GridListIterator::*GridListIteratorIsDone)(void) = &GridListIterator::Is_Done;
