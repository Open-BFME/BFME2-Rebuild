#include "Common/Coord3D.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000DFCAF name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x000DFCAF size=7 name=?get@Rva000DFCAFByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000DFCB6 size=23 name=?set@Coord3D@@QAEXPBUCoord3DBase@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
void (Coord3D::*Coord3DSet)(const Coord3DBase *a) = &Coord3D::set;
