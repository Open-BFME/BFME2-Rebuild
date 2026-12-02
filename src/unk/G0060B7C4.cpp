#include "Common/PooledString.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0060B7C4 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0060B7C4 size=9 name=??0PooledString@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0060B7CD size=21 name=??0PooledString@@QAE@PBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0060B7E2 size=13 name=?getLength@PooledString@@QBEHXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0060B7EF size=12 name=?isEmpty@PooledString@@QBE_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0060B7FB size=12 name=?isNotEmpty@PooledString@@QBE_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0060B807 size=7 name=?clear@PooledString@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0060B80E size=18 name=??4PooledString@@QAEAAV0@PBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0060B820 size=11 name=?getIdNoCase@PooledString@@QBEIXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0060B82B size=36 name=?isEqualNoCase@PooledString@@QBE_NABV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool PooledString::isEqualNoCase(const PooledString &that) const
{
	const StringEntry *mine = m_entry->m_noCase ? m_entry->m_noCase : m_entry;
	const StringEntry *theirs = that.m_entry->m_noCase ? that.m_entry->m_noCase : that.m_entry;
	return mine == theirs;
}
// FUNCTION: BFME2 0x0060B84F size=26 name=??6@YAAAVDebug@@AAV0@ABVPooledString@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
