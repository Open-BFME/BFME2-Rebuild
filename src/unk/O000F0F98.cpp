// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O000F0F98 name-evidence=L
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/W3DShadowGeometry.h"

// FUNCTION: BFME2 0x000F0FCD size=67 name=?GetPolygonIndex@W3DShadowGeometryMesh@@IBEXJPAF@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
void W3DShadowGeometryMesh::GetPolygonIndex(long polyIndex, Short *indexList) const
{
	const TriIndex &poly = m_mesh->Get_Array()[polyIndex];
	*indexList++ = m_parentVerts[poly.I];
	*indexList++ = m_parentVerts[poly.J];
	*indexList++ = m_parentVerts[poly.K];
}
// FUNCTION: BFME2 0x000F1018 size=424 name=?initFromMesh@W3DShadowGeometry@@QAEHPAVRenderObjClass@@HPAV1@@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F1212 size=790 name=?updateOptimalExtrusionPadding@W3DVolumetricShadow@@IAEXXZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F1528 size=355 name=??0W3DVolumetricShadow@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F168B size=13 name=?rva000F168B@W3DVolumetricShadow@@UAEXXZ evidence=X:proven (vtable+position) tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F16B4 size=129 name=?SetGeometry@W3DVolumetricShadow@@IAEXPAVW3DShadowGeometry@@@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F1735 size=149 name=?addSilhouetteEdge@W3DVolumetricShadow@@IAEXHPAUPolyNeighbor@@0@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F17CA size=149 name=?addNeighborlessEdges@W3DVolumetricShadow@@QAEXHPAUPolyNeighbor@@@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F185F size=158 name=?allocateShadowVolume@W3DVolumetricShadow@@IAE_NHHH@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F18FD size=82 name=?deleteShadowVolume@W3DVolumetricShadow@@IAEXH@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F1AD8 size=95 name=?rva000F1AD8@W3DShadowGeometryManager@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-fragment-path-elsewhere
