// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00530F47 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00530F47 size=103 name=??0BooleanBitmapSet@@QAE@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "GameLogic/PathfindZoneManager.h"
#include <new>
#include <string.h>

BooleanBitmapSet::BooleanBitmapSet(int numBits)
{
	m_curBitDiv32 = 0;
	m_curBit = 0;
	m_numBitsDiv32 = ((unsigned int(numBits) + 0x3FF) >> 5) & 0x7FFFFE0;
	m_bits = new unsigned int[m_numBitsDiv32];
	m_summaryBits = new unsigned int[m_numBitsDiv32 >> 5];
	memset(m_bits, 0, m_numBitsDiv32 * sizeof(unsigned int));
	memset(m_summaryBits, 0, (m_numBitsDiv32 >> 5) * sizeof(unsigned int));
}
