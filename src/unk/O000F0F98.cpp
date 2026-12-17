// cl: /O1
// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O000F0F98 name-evidence=L
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <string.h>
#include "GameClient/W3DShadowGeometry.h"
#include "WW3D2/MeshClass.h"
#include "WW3D2/MeshModelClass.h"
#include "GameClient/W3DVolumetricShadow.h"

// FUNCTION: BFME2 0x000F0FCD size=67 name=?GetPolygonIndex@W3DShadowGeometryMesh@@IBEXJPAF@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
void W3DShadowGeometryMesh::GetPolygonIndex(long polyIndex, Short *indexList) const
{
	const TriIndex &poly = m_mesh->Get_Array()[polyIndex];
	*indexList++ = m_parentVerts[poly.I];
	*indexList++ = m_parentVerts[poly.J];
	*indexList++ = m_parentVerts[poly.K];
}
// FUNCTION: BFME2 0x000F1018 size=424 name=?initFromMesh@W3DShadowGeometry@@QAEHPAVRenderObjClass@@HPAV1@@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
Int W3DShadowGeometry::initFromMesh(RenderObjClass *robj, Int meshIndex, W3DShadowGeometry *geometry)
{
	UnsignedShort vertParent[16384];

	Int j, k, newVertexCount;
	W3DShadowGeometryMesh *geomMesh = &m_meshList[m_meshCount];

	geomMesh->m_meshIndex = meshIndex;

	MeshClass *mesh = static_cast<MeshClass *>(robj);
	if (!mesh->Peek_Model()->Get_Flag(MeshGeometryClass::CAST_SHADOW))
		return FALSE;

	geomMesh->m_useSharedNormals = (mesh->Peek_Model()->Get_Flag(MeshGeometryClass::SKIN) != 0);

	MeshModelClass *mm = mesh->Peek_Model();
	geomMesh->m_numParentVerts = mm->Get_Vertex_Count();
	ShareBufferClass<Vector3> *vb = mm->Vertex[0];
	if (vb != NULL)
		vb->Add_Ref();
	geomMesh->m_vertexBuffer = vb;
	geomMesh->m_verts = vb->Get_Array();
	geomMesh->m_numPolygons = mm->Get_Polygon_Count();
	mm->Poly->Add_Ref();
	geomMesh->m_mesh = mm->Poly;

	if (geomMesh->m_numParentVerts > 16384)
		return FALSE;

	memset(vertParent, 0xffffffff, sizeof(vertParent));
	newVertexCount = geomMesh->m_numParentVerts;
	for (j = 0; j < geomMesh->m_numParentVerts; j++)
	{
		if (vertParent[j] != 0xffff)
			continue;

		const Vector3 *v_curr = &geomMesh->m_verts[j];

		for (k = j + 1; k < geomMesh->m_numParentVerts; k++)
		{
			Vector3 len(*v_curr - geomMesh->m_verts[k]);
			if (len.Length2() == 0)
			{
				vertParent[k] = j;
				newVertexCount--;
			}
		}
		vertParent[j] = j;
	}

	geomMesh->m_parentVerts = new UnsignedShort[geomMesh->m_numParentVerts];
	memcpy(geomMesh->m_parentVerts, vertParent, sizeof(UnsignedShort) * geomMesh->m_numParentVerts);
	geomMesh->m_numVerts = newVertexCount;
	m_numTotalsVerts += newVertexCount;
	geomMesh->m_parentGeometry = geometry;

	if (mesh->Peek_Model()->Get_Flag(MeshGeometryClass::SKIN))
	{
		geomMesh->m_verts = NULL;
	}
	m_numTotalsVerts += newVertexCount;

	m_meshCount++;
	return TRUE;
}

W3DShadowGeometryMesh::~W3DShadowGeometryMesh()
{
	deleteNeighbors();
	if (m_parentVerts)
		delete [] m_parentVerts;
	if (m_polygonNormals && !m_useSharedNormals)
		delete [] m_polygonNormals;
	if (m_mesh) {
		m_mesh->Release_Ref();
		m_mesh = NULL;
	}
	if (m_vertexBuffer) {
		m_vertexBuffer->Release_Ref();
		m_vertexBuffer = NULL;
	}
}

// FUNCTION: BFME2 0x000F1212 size=790 name=?updateOptimalExtrusionPadding@W3DVolumetricShadow@@IAEXXZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F1528 size=355 name=??0W3DVolumetricShadow@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F168B size=13 name=?rva000F168B@W3DVolumetricShadow@@UAEXXZ evidence=X:proven (vtable+position) tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F16B4 size=129 name=?SetGeometry@W3DVolumetricShadow@@IAEXPAVW3DShadowGeometry@@@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F1735 size=149 name=?addSilhouetteEdge@W3DVolumetricShadow@@IAEXHPAUPolyNeighbor@@0@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
void W3DVolumetricShadow::addSilhouetteEdge(Int meshIndex, PolyNeighbor *visible, PolyNeighbor *hidden)
{
	Int i;
	Int neighborIndex = 0;
	Short visibleIndexList[3];
	Short edgeStart, edgeEnd;
	W3DShadowGeometryMesh *geomMesh = &m_geometry->m_meshList[meshIndex];
	for (i = 0; i < MAX_POLYGON_NEIGHBORS; i++)
	{
		if (visible->neighbor[i].neighborIndex == hidden->myIndex)
		{
			neighborIndex = i;
			break;
		}
	}
	geomMesh->GetPolygonIndex(visible->myIndex, visibleIndexList);
	if (visibleIndexList[0] != visible->neighbor[neighborIndex].neighborEdgeIndex[0] &&
		visibleIndexList[0] != visible->neighbor[neighborIndex].neighborEdgeIndex[1])
	{
		edgeStart = visibleIndexList[1];
		edgeEnd = visibleIndexList[2];
	}
	else if (visibleIndexList[1] != visible->neighbor[neighborIndex].neighborEdgeIndex[0] &&
		visibleIndexList[1] != visible->neighbor[neighborIndex].neighborEdgeIndex[1])
	{
		edgeStart = visibleIndexList[2];
		edgeEnd = visibleIndexList[0];
	}
	else
	{
		edgeStart = visibleIndexList[0];
		edgeEnd = visibleIndexList[1];
	}
	addSilhouetteIndices(meshIndex, edgeStart, edgeEnd);
}
// FUNCTION: BFME2 0x000F17CA size=149 name=?addNeighborlessEdges@W3DVolumetricShadow@@QAEXHPAUPolyNeighbor@@@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
void W3DVolumetricShadow::addNeighborlessEdges(Int meshIndex, PolyNeighbor *us)
{
	Short vertexIndexList[3];
	Int i, j;
	Short edgeStart, edgeEnd;
	Bool addEdge;
	W3DShadowGeometryMesh *geomMesh = &m_geometry->m_meshList[meshIndex];
	geomMesh->GetPolygonIndex(us->myIndex, vertexIndexList);
	for (i = 0; i < 3; i++)
	{
		edgeStart = vertexIndexList[i];
		if (i == 2)
			edgeEnd = vertexIndexList[0];
		else
			edgeEnd = vertexIndexList[i + 1];
		addEdge = TRUE;
		for (j = 0; j < MAX_POLYGON_NEIGHBORS; j++)
		{
			if (us->neighbor[j].neighborIndex != -1)
			{
				if ((us->neighbor[j].neighborEdgeIndex[0] == edgeStart &&
					us->neighbor[j].neighborEdgeIndex[1] == edgeEnd) ||
					(us->neighbor[j].neighborEdgeIndex[1] == edgeStart &&
					us->neighbor[j].neighborEdgeIndex[0] == edgeEnd))
				{
					addEdge = FALSE;
					break;
				}
			}
		}
		if (addEdge == TRUE)
			addSilhouetteIndices(meshIndex, edgeStart, edgeEnd);
	}
}
// FUNCTION: BFME2 0x000F185F size=158 name=?allocateShadowVolume@W3DVolumetricShadow@@IAE_NHHH@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F18FD size=82 name=?deleteShadowVolume@W3DVolumetricShadow@@IAEXH@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x000F1AD8 size=95 name=?rva000F1AD8@W3DShadowGeometryManager@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-fragment-path-elsewhere
