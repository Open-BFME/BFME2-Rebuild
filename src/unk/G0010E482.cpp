// cl: /O1
#include "WW3D2/MaterialInfoClass.h"
#include "WW3D2/VertexMaterialClass.h"
#include "WW3D2/MeshClass.h"
#include "WW3D2/MeshModelClass.h"
#include "WW3D2/RenderObjClass.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0010E482 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0010E482 size=34 name=?rva0010E482@Rva0010E482@@QAEHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0010E4A4 size=14 name=?rva0010E4A4@Rva0010E4A4Words@@QBEII@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0010E4B2 size=20 name=?rva0010E4B2@Rva0010E4B2Words@@QBEII@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0010E4C6 size=14 name=?rva0010E4C6@Rva0010E4C6@@QAEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0010E4D4 size=34 name=?rva0010E4D4@Rva0010E4D4@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void MaterialInfoClass::Make_Vertex_Materials_Unique(void)
{
	int vmat_count = VertexMaterials.Count();
	for (int i = 0; i < vmat_count; i++) {
		VertexMaterials[i]->Make_Unique();
	}
}

static const int CLASSID_MESH = 0;

// FUNCTION: BFME2 0x0010E4F6 size=172 name=?rva0010E4F6@@YAXPAX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Make_Unique(RenderObjClass *robj, bool geometry)
{
	if (robj != NULL) {
		if (robj->Class_ID() == CLASSID_MESH) {
			MeshClass *mesh = static_cast<MeshClass *>(robj);
			mesh->Make_Unique();
			MaterialInfoClass *material = mesh->Get_Material_Info();
			material->Make_Vertex_Materials_Unique();
			if (material != NULL)
				material->Release_Ref();
			if (geometry) {
				MeshModelClass *model = mesh->Get_Model();
				model->Make_Geometry_Unique();
				if (model != NULL)
					model->Release_Ref();
			}
		} else {
			int count = robj->Get_Num_Sub_Objects();
			for (int i = 0; i < count; i++) {
				RenderObjClass *sub_obj = robj->Get_Sub_Object(i);
				Make_Unique(sub_obj, geometry);
				if (sub_obj != NULL)
					sub_obj->Release_Ref();
			}
		}
	}
}
