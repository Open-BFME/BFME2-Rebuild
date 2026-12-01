// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0020E1FD name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/DwordSetter0020E1FD.h"
#include "Common/PairAssign003C5E10.h"
#include "Common/Snapshot78.h"

// FUNCTION: BFME2 0x0020E1FD size=8 name=?disable@Rva0020E1FDDwordSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0020E1FDDwordSetter::disable()
{
	m_disabled = 1;
}
// FUNCTION: BFME2 0x0020E229 size=18 name=?set@Rva003C5E10PairAssign@@QAEXABUPairRva003C5E10PairAssign@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva003C5E10PairAssign::set(const PairRva003C5E10PairAssign &source)
{
	m_first = source.first;
	m_second = source.second;
}
// FUNCTION: BFME2 0x0020E23B size=21 name=?reset@Snapshot78@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void Snapshot78::reset()
{
	m_a = 0;
	m_b = 0;
	m_c = 0;
	m_d = 0;
	m_e = 0;
	m_f = 0;
}
// FUNCTION: BFME2 0x0020E250 size=43 name=?rva0020E250@LivingWorldRegionManager@@QAEXABV1@@Z evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
