// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0030B31A name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0030B31A size=41 name=?Rva0030B31ASwap@@YAXPAURegion2D@@0@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030B343 size=53 name=?swapPoints@@YAXAAURva0030D111Point@@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include "Common/AreaPolygon.h"
#include "Common/Region2D.h"

void Rva0030B31ASwap(Region2D *first, Region2D *second)
{
	Region2D temp(*first);
	*first = *second;
	*second = temp;
}

#include "Common/Coord2D.h"

void swapPoints(Coord2D &first, Coord2D &second)
{
	Coord2D temp = first;
	first = second;
	second = temp;
}
