#include "WWLib/multilist.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00065866 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00065866 size=15 name=?First@GenericMultiListIterator@@QAEXPAVGenericMultiListClass@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
void (GenericMultiListIterator::*GenericMultiListIteratorFirstWithGenericMultiListClass)(GenericMultiListClass *list) = &GenericMultiListIterator::First;
// FUNCTION: BFME2 0x00065875 size=9 name=?First@GenericMultiListIterator@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
void (GenericMultiListIterator::*GenericMultiListIteratorFirst)(void) = &GenericMultiListIterator::First;
// FUNCTION: BFME2 0x0006587E size=10 name=?Next@GenericMultiListIterator@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
void (GenericMultiListIterator::*GenericMultiListIteratorNext)(void) = &GenericMultiListIterator::Next;
// FUNCTION: BFME2 0x00065888 size=16 name=?Is_Done@GenericMultiListIterator@@QAE_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
bool (GenericMultiListIterator::*GenericMultiListIteratorIsDone)(void) = &GenericMultiListIterator::Is_Done;
