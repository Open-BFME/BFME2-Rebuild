// BFMECRCWriter.h: an XferSave that also folds every transferred byte into a running CRC.
// Target facts (retail game.dat): +0x40 is not touched by the two members here; +0x44 UnsignedInt m_crc.
// Open (0x0060D4C9) opens the save with version 1 and no string table when IsLightCRC reports true,
// then clears the CRC; XferData (slot 38, 0x0060D4FA) writes through XferSave first.
#pragma once
#ifndef BFME2_BFMECRCWRITER_H
#define BFME2_BFMECRCWRITER_H

#include "Common/XferSave.h"

class BFMECRCWriter : public XferSave
{
public:
	UnsignedByte Open(File *file);

protected:
	virtual void XferData(UnsignedInt type, void *data, UnsignedInt size);		// slot 38, 0x0060D4FA

private:
	UnsignedInt m_unk0x40;														// +0x40
	UnsignedInt m_crc;															// +0x44
};

#endif
