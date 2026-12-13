#include "Common/UnicodeString.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00006D12 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00006D12 size=18 name=??YAsciiString@@QAEAAV0@ABV0@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00006D24 size=18 name=??YUnicodeString@@QAEAAV0@ABV0@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
UnicodeString &(UnicodeString::*UnicodeStringAppendString)(const UnicodeString &) = &UnicodeString::operator+=;
// FUNCTION: BFME2 0x00006EE0 size=5 name=??2@YAPAXIPAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
