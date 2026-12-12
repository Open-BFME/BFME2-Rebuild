// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00149520 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WW3D2/MeshModelClass.h"

// FUNCTION: BFME2 0x00149520 size=28 name=?Set_Single_Shader@MeshModelClass@@QAEXVShaderClass@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retain the standalone setter without a global member pointer initializer.
typedef void (MeshModelClass::*SingleShaderSetter)(ShaderClass, int);
inline SingleShaderSetter GetSingleShaderSetter()
{
    return &MeshModelClass::Set_Single_Shader;
}
