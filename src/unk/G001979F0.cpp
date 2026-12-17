// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#include "WW3D2/AABTreeClass.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001979F0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x001979F0 size=124 name=?Cull@OBBoxIntersectionTestClass@@QAE_NABVVector3@@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00197A70 size=7 name=?Is_Leaf@CullNodeStruct@AABTreeClass@@QAE_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool AABTreeClass::CullNodeStruct::Is_Leaf(void)
{
	return (FrontOrPoly0 & AABTREE_LEAF_FLAG) != 0;
}

// FUNCTION: BFME2 0x00197A80 size=9 name=?Get_Poly0@CullNodeStruct@AABTreeClass@@QAEHXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int AABTreeClass::CullNodeStruct::Get_Poly0(void)
{
	return FrontOrPoly0 & ~AABTREE_LEAF_FLAG;
}

// FUNCTION: BFME2 0x00197A90 size=15 name=?Set_Poly0@CullNodeStruct@AABTreeClass@@QAEXK@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AABTreeClass::CullNodeStruct::Set_Poly0(unsigned long index)
{
	FrontOrPoly0 = (index | AABTREE_LEAF_FLAG);
}

// FUNCTION: BFME2 0x00197AA0 size=153 name=?Overlap_Test@CollisionMath@@SA?AW4OverlapType@1@ABVVector3@@0ABVLineSegClass@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
