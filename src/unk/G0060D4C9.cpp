// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0060D4C9 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/BFMECRCWriter.h"
#include "Common/File.h"
// FUNCTION: BFME2 0x0060D4C9 size=49 name=?rva0060D4C9@Rva0060D4C9@@QAEEPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
UnsignedByte BFMECRCWriter::Open(File *file)
{
	if (file != 0 && !XferSave::Open(file, 1, !IsLightCRC()))
		return 0;
	m_crc = 0;
	return 1;
}

// FUNCTION: BFME2 0x0060D4FA size=107 name=?bfmeUpdate@BFMECRCWriter@@UAEXPAXPBXI@Z evidence=S:strong (vtable) tier=B hypothesis:mm1-gap-unit
void BFMECRCWriter::XferData(UnsignedInt type, void *data, UnsignedInt size)
{
	if (data == 0 && size != 0)
		return;
	XferSave::XferData(type, data, size);
	const UnsignedInt *words = static_cast<const UnsignedInt *>(data);
	while (size >= 4)
	{
		m_crc = (m_crc >> 31) + m_crc * 2 + *words++;
		size -= 4;
	}
	const void *rest = words;
	const unsigned char *bytes = static_cast<const unsigned char *>(rest);
	while (size != 0)
	{
		m_crc = (m_crc >> 31) + m_crc * 2 + *bytes++;
		size--;
	}
}
