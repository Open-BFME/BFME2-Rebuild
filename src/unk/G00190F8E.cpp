// dxsdk
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00190F8E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00190F8E size=217 name=?Rva00190F8E_BindStandardSemantics@@YAXPAVFXShaderParameterBinder@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include <string.h>
#include <d3dx9effect.h>
#include "WW3D2/FXShaderParameterBinder.h"

namespace
{
	const char MatrixNames[5][32] = { "World", "View", "Projection", "WorldView", "WorldViewProjection" };
	const char MatrixSemantics[5][64] = {
		"Sas.Skeleton.MeshToJointToWorld[0]",
		"Sas.Camera.WorldToView",
		"Sas.Camera.Projection",
		"Sas.Skeleton.MeshToJointToView[0]",
		"Sas.Skeleton.MeshToJointToProjection[0]"
	};
	const char MatrixSuffixes[3][32] = { "", "Inverse", "InverseTranspose" };
	const char ScalarNames[2][32] = { "Time", "Ambient" };
	const char ScalarSemantics[2][32] = { "Sas.Time.Now", "Sas.AmbientLight[0].Color" };
}

void BindStandardSemantics(FXShaderParameterBinder *binder)
{
	ID3DXEffect *effect = binder->GetEffect();
	char buffer[64];

	for (int i = 0; i < 5; ++i)
	{
		for (int j = 0; j < 3; ++j)
		{
			strcpy(buffer, MatrixNames[i]);
			strcat(buffer, MatrixSuffixes[j]);
			D3DXHANDLE handle = effect->GetParameterBySemantic(0, buffer);
			if (handle)
			{
				strcpy(buffer, MatrixSemantics[i]);
				if (MatrixSuffixes[j][0])
				{
					strcat(buffer, ".");
					strcat(buffer, MatrixSuffixes[j]);
				}
				binder->ResolveBindings(buffer, handle);
			}
		}
	}

	for (int i = 0; i < 2; ++i)
	{
		D3DXHANDLE handle = effect->GetParameterBySemantic(0, ScalarNames[i]);
		if (handle)
			binder->ResolveBindings(ScalarSemantics[i], handle);
	}
}
