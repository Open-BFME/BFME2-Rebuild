// cl: /O2 /G6 /MD
#include "Apt/AptRenderingContext.h"
extern void (__cdecl *aptNotifyVertexMatrixChanged)(AptMatrix *matrix);
void rva0070E5D0(const AptMatrix *a, const AptMatrix *b, AptMatrix *out);
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0070E5D0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0070E5D0 size=230 name=?rva0070E5D0@@YAXPBUAptMatrix@@0PAU1@@Z evidence=X:map request (no_map_row, vtable split, 2 refs) tier=B hypothesis:mm1-gap-unit
// Concatenates two 2D affine matrices into out (both inputs are copied first, so out may alias either);
// the products are summed in double precision.
void rva0070E5D0(const AptMatrix *a, const AptMatrix *b, AptMatrix *out)
{
	const AptMatrix first = *a;
	const AptMatrix second = *b;
	out->element[0] = (double)second.element[0] * first.element[0] + (double)second.element[1] * first.element[2];
	out->element[1] = (double)second.element[0] * first.element[1] + (double)second.element[1] * first.element[3];
	out->element[2] = (double)second.element[2] * first.element[0] + (double)second.element[3] * first.element[2];
	out->element[3] = (double)second.element[2] * first.element[1] + (double)second.element[3] * first.element[3];
	out->element[4] = (double)second.element[4] * first.element[0] + (double)second.element[5] * first.element[2] + first.element[4];
	out->element[5] = (double)second.element[4] * first.element[1] + (double)second.element[5] * first.element[3] + first.element[5];
}

// FUNCTION: BFME2 0x0070E6C0 size=30 name=?multiplyVertexMatrix@AptRenderingContext@@QAEXPBUAptMatrix@@@Z evidence=X:map request (standalone ca6e45a3dd) tier=B hypothesis:mm1-gap-unit
void AptRenderingContext::multiplyVertexMatrix(const AptMatrix *matrix)
{
	rva0070E5D0(&curVertexMatrix, matrix, &curVertexMatrix);
	aptNotifyVertexMatrixChanged(&curVertexMatrix);
}
// FUNCTION: BFME2 0x0070E6E0 size=544 name=?bfmeApplyXS@BfmeThingXS@@QAEXPAX0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
