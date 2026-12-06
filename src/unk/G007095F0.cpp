// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G007095F0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Apt/AptInitParmsT.h"
#include "Apt/AptScriptFunctionBase.h"

extern AptValue *gpUndefinedValue;

// FUNCTION: BFME2 0x007095F0 size=20 name=?body@Rva008C4510Body@@QBEHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00709610 size=91 name=?InitializeStaticData@AptScriptFunctionBase@@SAXABUAptInitParmsT@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptScriptFunctionBase::InitializeStaticData(const AptInitParmsT &parms)
{
	snRegisterBlockSize = parms.iRegArraySize;
	spRegBlockBase = new AptValue *[snRegisterBlockSize];
	spRegBlockCurrentFrameBase = 0;
	snRegBlockCurrentFrameCount = 0;

	for (int i = 0; i < snRegisterBlockSize; ++i)
		spRegBlockBase[i] = gpUndefinedValue;
}
