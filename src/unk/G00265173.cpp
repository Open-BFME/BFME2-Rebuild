// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00265173 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/FreelistPool.h"
#include "Common/ObjectIDListType.h"
#include "GameLogic/PathNode.h"

// FUNCTION: BFME2 0x00265173 size=225 name=?rva00265173@Rva00265173@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00265459 size=13 name=?rva00265459@Rva00263546@@QBE_NPBV1@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00265466 size=24 name=?Rva00265466@@YGXPAXI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void __stdcall FreeObjectIDListNode(ObjectID *node, size_t)
{
	if (node)
		FreelistAllocator<ObjectID>().deallocate(node, 1);
}

// FUNCTION: BFME2 0x0026547E size=10 name=?rva0026547E@@YAPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
template class AutoPoolClass<PathNode, 128>;
