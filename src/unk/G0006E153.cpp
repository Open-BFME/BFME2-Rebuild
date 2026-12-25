#include "Common/GameLOD.h"

extern bool bfmeOnlyEmissiveDraws;

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0006E153 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0006E153 size=8 name=?rva0006E153@Rva0006614F@@SAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "WW3D2/ShaderClass.h"

void invalidateShaderState()
{
	ShaderClass::Invalidate();
}

// FUNCTION: BFME2 0x0006E15B size=10 name=?rva0006E15B@@YAX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
extern bool ShaderAlphaReferenceOverride;

void setShaderAlphaReferenceOverride(bool enabled)
{
	ShaderAlphaReferenceOverride = enabled;
}

// FUNCTION: BFME2 0x0006E165 size=10 name=?rva0006E165@@YAXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
extern unsigned char ShaderAlphaReference;

void setShaderAlphaReference(unsigned char reference)
{
	ShaderAlphaReference = reference;
}

// FUNCTION: BFME2 0x0006E16F size=6 name=?getLODTextureReduction@@YAHXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int getLODTextureReduction()
{
	return LODTextureReduction;
}

// FUNCTION: BFME2 0x0006E175 size=6 name=?rva0006E175@Rva0006614F@@SA_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "WW3D2/WW3D.h"

bool isRenderingShadowMap()
{
	return WW3D::Is_Currently_Rendering_Shadow_Map();
}

// FUNCTION: BFME2 0x0006E17B size=10 name=?rva0006E17B@@YAX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void rva0006E17B(bool enabled)
{
	bfmeOnlyEmissiveDraws = enabled;
}
// FUNCTION: BFME2 0x0006E185 size=8 name=?get@Rva0006E185WordIntField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
