// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0060B7C4 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <string.h>
#include "Common/PooledString.h"
#include "debug/Debug.h"

// FUNCTION: BFME2 0x0060B7C4 size=9 name=??0PooledString@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
PooledString::PooledString()
	: m_entry(&m_null)
{
}
// FUNCTION: BFME2 0x0060B7CD size=21 name=??0PooledString@@QAE@PBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
PooledString::PooledString(const char *text)
	: m_entry(0)
{
	setString(text);
}
// FUNCTION: BFME2 0x0060B7E2 size=13 name=?getLength@PooledString@@QBEHXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int PooledString::getLength() const
{
	return strlen(m_entry->m_text);
}
// FUNCTION: BFME2 0x0060B7EF size=12 name=?isEmpty@PooledString@@QBE_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool PooledString::isEmpty() const
{
	return m_entry == &m_null;
}
// FUNCTION: BFME2 0x0060B7FB size=12 name=?isNotEmpty@PooledString@@QBE_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool PooledString::isNotEmpty() const
{
	return m_entry != &m_null;
}
// FUNCTION: BFME2 0x0060B807 size=7 name=?clear@PooledString@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void PooledString::clear()
{
	m_entry = &m_null;
}
// FUNCTION: BFME2 0x0060B80E size=18 name=??4PooledString@@QAEAAV0@PBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
PooledString &PooledString::operator=(const char *text)
{
	setString(text);
	return *this;
}
// FUNCTION: BFME2 0x0060B820 size=11 name=?getIdNoCase@PooledString@@QBEIXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int PooledString::getIdNoCase() const
{
	StringEntry *entry = m_entry;
	return (unsigned int)(entry->m_noCase ? entry->m_noCase : entry);
}
// FUNCTION: BFME2 0x0060B82B size=36 name=?isEqualNoCase@PooledString@@QBE_NABV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool PooledString::isEqualNoCase(const PooledString &that) const
{
	return getIdNoCase() == that.getIdNoCase();
}
// FUNCTION: BFME2 0x0060B84F size=26 name=??6@YAAAVDebug@@AAV0@ABVPooledString@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Debug &operator<<(Debug &debug, const PooledString &str)
{
	debug << str.m_entry->m_text;
	return debug;
}
