// cl: /O1
#include "WW3D2/MeshMatDescClass.h"
#include "WW3D2/FXShaderParameterList.h"
#include "WW3D2/FXShaderParameter.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00199FA5 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00199FA5 size=39 name=?rva00199FA5@@YA_NPAVRva00199FA5Rec@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool Restore_FXShader_Pass0(MeshMatDescClass *material)
{
	if (!material->Has_Stored_Pass0_State())
		return false;

	material->Set_Single_FXShader(NULL);
	material->Store_Pass0_State(false);
	return true;
}
// FUNCTION: BFME2 0x00199FCC size=47 name=?rva00199FCC@Rva00199FCC@@QAEPAXABVAsciiString@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
FXShaderParameter *FXShaderParameterList::Find(const AsciiString &name)
{
	FXShaderParameter *it = m_begin;
	while (it != m_end && it->Name.compareNoCase(name) != 0)
		++it;
	return it != m_end ? it : NULL;
}
// FUNCTION: BFME2 0x00199FFB size=3841 name=?rva00199FFB@Rva00199FFB@@SA_NPAVMeshMatDescClass@@PAVMeshModelClass@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
