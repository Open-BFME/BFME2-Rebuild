// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G006021CA name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <string.h>
#include "Common/GameMemory.h"
#include "Common/MemoryWriteFile.h"

// FUNCTION: BFME2 0x006021CA size=139 name=?write@MemoryWriteFile@@UAEHPBXH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int MemoryWriteFile::write(const void *buffer, int bytes)
{
	if (bytes < 0)
	{
		return -1;
	}

	if (bytes > 0 && buffer == 0)
	{
		return -1;
	}

	if (buffer == 0)
	{
		return 0;
	}

	if (bytes == 0)
	{
		return 0;
	}

	if (m_pos > m_size)
	{
		m_pos = 0;
	}

	unsigned int end = m_pos + bytes;
	if (end > m_capacity)
	{
		m_capacity = end * 2 + 0x1000;
		void *grown = reallocateBlock(m_data, m_capacity, 0);
		m_data = static_cast<char *>(grown);
	}

	if (m_data == 0)
	{
		return -1;
	}

	memcpy(m_data + m_pos, buffer, bytes);
	m_pos += bytes;
	if (m_pos > m_size)
	{
		m_size = m_pos;
	}

	return bytes;
}
