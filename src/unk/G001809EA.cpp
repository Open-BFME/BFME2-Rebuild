// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001809EA name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include "assetmanager/HierarchyPrototypeFactory.h"

// The asset manager's registry front end: whether an asset of this name is
// known, and adding a new factory. Their real names are not recovered.
bool Render_Obj_Exists(const char *name);
void Add_Prototype(AssetFactoryBase *factory);

// FUNCTION: BFME2 0x001809EA size=92 name=?Rva001809EACreate@@YAXPBDHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void RegisterHierarchyPrototype(const char *name, int a, int b)
{
	if (name != 0 && !Render_Obj_Exists(name))
		Add_Prototype(new HierarchyPrototypeFactory(name, a, b));
}
