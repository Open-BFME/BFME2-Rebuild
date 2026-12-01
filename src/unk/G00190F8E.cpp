// dxsdk
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00190F8E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#define NOMINMAX
#include <d3dx9effect.h>
#include <string.h>
#include "WW3D2/FXShaderParameterBinder.h"

extern char s_matrixSemantics[5][32];
extern char s_matrixAddresses[5][2][32];
extern char s_matrixSuffixes[3][32];
extern char s_otherSemantics[2][32];
extern char s_otherAddresses[2][32];

// FUNCTION: BFME2 0x00190F8E size=217 name=?Rva00190F8E_BindStandardSemantics@@YAXPAVFXShaderParameterBinder@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void BindStandardSemantics(FXShaderParameterBinder *binder)
{
	ID3DXEffect *effect = binder->GetEffect();
	char name[64];
	int i;
	int j;

	for (i = 0; i < 5; i++) {
		for (j = 0; j < 3; j++) {
			strcpy(name, s_matrixSemantics[i]);
			strcat(name, s_matrixSuffixes[j]);
			D3DXHANDLE handle = effect->GetParameterBySemantic(NULL, name);
			if (handle) {
				strcpy(name, s_matrixAddresses[i][0]);
				if (s_matrixSuffixes[j][0]) {
					strcat(name, ".");
					strcat(name, s_matrixSuffixes[j]);
				}
				binder->ResolveBindings(name, handle);
			}
		}
	}
	for (i = 0; i < 2; i++) {
		D3DXHANDLE handle = effect->GetParameterBySemantic(NULL, s_otherSemantics[i]);
		if (handle)
			binder->ResolveBindings(s_otherAddresses[i], handle);
	}
}
