#include "Common/GameLOD.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00201D34 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00201D34 size=10 name=?setLODTextureReduction@@YAXH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void setLODTextureReduction(int reduction)
{
	LODTextureReduction = reduction;
}

// FUNCTION: BFME2 0x00201D3E size=10 name=?setLODMeshCacheSetting@@YAXE@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void setLODMeshCacheSetting(unsigned char setting)
{
	LODMeshCacheSetting = setting;
}

