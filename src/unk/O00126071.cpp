// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O00126071 name-evidence=Z
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WWLib/cpudetect.h"

// FUNCTION: BFME2 0x00126071 size=6 name=?Has_CMOV_Instruction@CPUDetectClass@@SA_NXZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
bool CPUDetectClass::Has_CMOV_Instruction()
{
	return HasCMOVSupport;
}
