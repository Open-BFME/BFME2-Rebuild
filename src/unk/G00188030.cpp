// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00188030 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WW3D2/MeshModelClass.h"
#include "WW3D2/MaterialInfoClass.h"

// FUNCTION: BFME2 0x00188030 size=15 name=?Set_Pass_Count@MeshModelClass@@QAEXH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
// Typed on the first base class so the member pointer is one word and needs no dynamic initializer.
void (RefCountClass::*MeshModelClassSetPassCount)(int passes) = static_cast<void (RefCountClass::*)(int passes)>(&MeshModelClass::Set_Pass_Count);
// FUNCTION: BFME2 0x00188040 size=33 name=?Set_Shader@MeshModelClass@@QAEXHVShaderClass@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00188070 size=13 name=?set@Rva00188070ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00188080 size=7 name=?get@Rva00188080ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001880E0 size=67 name=?Compute_Ram_Size@MeshModelClass@@QAEHXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int MeshModelClass::Compute_Ram_Size(void)
{
	int size = MeshGeometryClass::Compute_Ram_Size();
	if (DefMatDesc != NULL) size += DefMatDesc->Compute_Ram_Size();
	if (AlternateMatDesc != NULL) size += AlternateMatDesc->Compute_Ram_Size();
	if (MatInfo != NULL) size += MatInfo->Compute_Ram_Size();
	return size;
}
// FUNCTION: BFME2 0x00188130 size=52 name=?readBlock@Rva0096D2C0Owner@@QAE_NPAVBfmeChunkVFC@@PAURva0096D2C0Record@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00188170 size=5 name=?testFunc@Rva0073BAA0Base@@UAEDHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
