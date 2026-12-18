// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// cl: /O2
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0016EB50 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WW3D2/MeshModelClass.h"

// FUNCTION: BFME2 0x0016EB50 size=29 name=?rva0016EB50@Rva0016EB50@@QAEPAUGapRefItem@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0016EB70 size=35 name=?Get_Single_Material@MeshModelClass@@QBEPAVVertexMaterialClass@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
VertexMaterialClass *MeshModelClass::Get_Single_Material(int pass) const
{
	return CurMatDesc->Get_Single_Material(pass);
}
