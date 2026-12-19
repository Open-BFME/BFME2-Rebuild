// dxsdk
#include "WW3D2/dxwrapper.h"
#include "WWLib/cpudetect.h"
#include <math.h>
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <d3dx9math.h>
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00075295 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00075295 size=40 name=?bfmeGoVKH@BfmeThingVKH@@QAE?AUBfmeMat4VKH@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
static D3DXMATRIX (D3DXMATRIX::*const s_matMul)(const D3DXMATRIX &) const = &D3DXMATRIX::operator*;
// FUNCTION: BFME2 0x000752BD size=6 name=?Rva000752BDGet@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
CPUDetectClass::ProcessorManufacturerType getProcessorManufacturer()
{
	return CPUDetectClass::ProcessorManufacturer;
}

// FUNCTION: BFME2 0x000752C3 size=6 name=?Rva000752C3Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
CPUDetectClass::IntelProcessorType getIntelProcessorType()
{
	return CPUDetectClass::IntelProcessor;
}

// FUNCTION: BFME2 0x000752C9 size=6 name=?Rva000752C9Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
CPUDetectClass::AMDProcessorType getAMDProcessorType()
{
	return CPUDetectClass::AMDProcessor;
}

// FUNCTION: BFME2 0x000752CF size=6 name=?Rva000752CFGet@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva000752CFGet()
{
	return CPUDetectClass::ProcessorSpeed;
}
// FUNCTION: BFME2 0x000752D5 size=12 name=?rva000752D5@Rva000752D5@@SA_KXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
extern unsigned __int64 s_timestamp64;
unsigned __int64 Get_Timestamp64()
{
	return s_timestamp64;
}
// FUNCTION: BFME2 0x000752E1 size=17 name=?rva000752E1@@YAMM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
float Exp(float x)
{
	return (float)exp((double)x);
}
// FUNCTION: BFME2 0x000752F2 size=6 name=?Rva000752F2Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
IDirect3D9 *getDirect3DInterface()
{
	return DXWrapper::_Get_D3D8();
}

// FUNCTION: BFME2 0x000752F8 size=25 name=?run_0071be90@@YAXPAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Direct3D 9 device slot 107 (+0x1AC) is SetPixelShader.
void Set_Pixel_Shader(IDirect3DPixelShader9 *shader)
{
	DXWrapper::_Get_D3D_Device8()->SetPixelShader(shader);
	number_of_DX8_calls++;
}
// FUNCTION: BFME2 0x00075311 size=25 name=?bfmeGoELHa@@YAXPAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Direct3D 9 device slot 89 (+0x164) is SetFVF.
void Set_FVF(DWORD fvf)
{
	DXWrapper::_Get_D3D_Device8()->SetFVF(fvf);
	number_of_DX8_calls++;
}
// FUNCTION: BFME2 0x0007532A size=25 name=?run_00716500@@YAXPAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Direct3D 9 device slot 87 (+0x15C) is SetVertexDeclaration.
void Set_Vertex_Declaration(IDirect3DVertexDeclaration9 *declaration)
{
	DXWrapper::_Get_D3D_Device8()->SetVertexDeclaration(declaration);
	number_of_DX8_calls++;
}
