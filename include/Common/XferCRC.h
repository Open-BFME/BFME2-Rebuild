// XferCRC.h: an XferSave that, instead of keeping the written bytes, folds them into a rolling checksum.
#pragma once
#ifndef BFME2_XFERCRC_H
#define BFME2_XFERCRC_H

#include "Common/GameType.h"
#include "Common/XferSave.h"

class XferCRC : public XferSave
{
public:
	UnsignedByte Open(File *file);

private:
	UnsignedInt m_unk0x40;														// +0x40
	UnsignedInt m_crc;															// +0x44
};

#endif
