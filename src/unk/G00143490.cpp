// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00143490 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WW3D2/MeshModelClass.h"
// FUNCTION: BFME2 0x00143490 size=9 name=?Get_Pass_Count@MeshModelClass@@QBEHXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001434A0 size=33 name=?rva001434A0@MeshModelClass@@QBEHXZ evidence=S:strong (position+fit) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001434D0 size=26 name=?Get_Single_Shader@MeshModelClass@@QBE?AVShaderClass@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Keep the standalone copy of the inline getter without a global initializer.
typedef ShaderClass (MeshModelClass::*SingleShaderLookup)(int) const;
inline SingleShaderLookup GetSingleShaderLookup()
{
    return &MeshModelClass::Get_Single_Shader;
}

// FUNCTION: BFME2 0x001434F0 size=27 name=?Has_Material_Array@MeshModelClass@@QBE_NH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00143510 size=27 name=?Has_Shader_Array@MeshModelClass@@QBE_NH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00143530 size=31 name=?Has_Texture_Array@MeshModelClass@@QBE_NHH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool MeshModelClass::Has_Texture_Array(int pass, int stage) const
{
	return CurMatDesc->TextureArray[pass][stage] != NULL;
}
// FUNCTION: BFME2 0x00143550 size=11 name=?Peek_Material@MeshModelClass@@QBEPAVVertexMaterialClass@@HH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00143560 size=48 name=?bfmeGet@MeshModelClass@@QBE?AVBfmeHandleCX@@HHH@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00143590 size=7 name=?get@Rva00143590DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

int (MeshModelClass::*const GetPassCountMember)(void) const = &MeshModelClass::Get_Pass_Count;
bool (MeshModelClass::*const HasMaterialArrayMember)(int) const = &MeshModelClass::Has_Material_Array;
bool (MeshModelClass::*const HasShaderArrayMember)(int) const = &MeshModelClass::Has_Shader_Array;
VertexMaterialClass *(MeshModelClass::*const PeekMaterialMember)(int, int) const = &MeshModelClass::Peek_Material;
