// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00549C91 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00549C91 size=29 name=??RBfmeE12Cmp00422291@@QBE_NABUBfmeE12@@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00549CAE size=29 name=??RBfmeCopyRecord8CmpDescending@@QBE_NABUBfmeCopyRecord8@@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include "Common/BfmeSortKeyCmp.h"

bool BfmeE12Cmp00422291::operator()(const BfmeE12 &lhs, const BfmeE12 &rhs) const
{
	return rhs.m_key > lhs.m_key;
}

bool BfmeCopyRecord8CmpDescending::operator()(const BfmeCopyRecord8 &lhs, const BfmeCopyRecord8 &rhs) const
{
	return lhs.m_key > rhs.m_key;
}
