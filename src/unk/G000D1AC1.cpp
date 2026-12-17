// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000D1AC1 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WW3D2/MeshModelClass.h"

// FUNCTION: BFME2 0x000D1AC1 size=20 name=?Peek_Single_Material@MeshModelClass@@QBEPAVVertexMaterialClass@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Keep the standalone copy of the inline method without a global initializer.
typedef VertexMaterialClass *(MeshModelClass::*MaterialLookup)(int) const;
inline MaterialLookup GetSingleMaterialLookup()
{
    return &MeshModelClass::Peek_Single_Material;
}

// FUNCTION: BFME2 0x000D1AD5 size=30 name=?Get_Shader@MeshModelClass@@QBE?AVShaderClass@@HH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
// Typed on the first base class so the member pointer is one word and needs no dynamic initializer.
ShaderClass (RefCountClass::*MeshModelClassGetShader)(int pidx, int pass) const = static_cast<ShaderClass (RefCountClass::*)(int pidx, int pass) const>(&MeshModelClass::Get_Shader);
