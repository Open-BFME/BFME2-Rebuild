// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001989E0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WWMath/AAPlaneClass.h"
#include "WW3D2/AABTreeBuilderClass.h"
// FUNCTION: BFME2 0x001989E0 size=22 name=??0AAPlaneClass@@QAE@W4AxisEnum@0@M@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
AAPlaneClass::AAPlaneClass(AxisEnum normal, Real dist) :
	Normal(normal),
	Dist(dist)
{
}
// FUNCTION: BFME2 0x00198A00 size=20 name=?Set@AAPlaneClass@@QAEXW4AxisEnum@1@M@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AAPlaneClass::Set(AxisEnum normal, Real dist)
{
	Normal = normal;
	Dist = dist;
}
// FUNCTION: BFME2 0x00198A20 size=52 name=??0CullNodeStruct@AABTreeBuilderClass@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
AABTreeBuilderClass::CullNodeStruct::CullNodeStruct(void) :
	Index(0),
	Min(0, 0, 0),
	Max(0, 0, 0),
	Front(NULL),
	Back(NULL),
	PolyCount(0),
	PolyIndices(NULL)
{
}
// FUNCTION: BFME2 0x00198A60 size=69 name=??1CullNodeStruct@AABTreeBuilderClass@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
