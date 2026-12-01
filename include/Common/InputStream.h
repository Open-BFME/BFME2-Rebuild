// InputStream: byte source interface used when reading terrain texture files.
#pragma once
#ifndef BFME2_COMMON_INPUTSTREAM_H
#define BFME2_COMMON_INPUTSTREAM_H

#include "Common/GameType.h"
#include "WWLib/targa.h"

class InputStream
{
public:
	// Slot 0. Terrain texture readers pull the targa header through it.
	virtual Int read(TGAHeader *header, Int numBytes) = 0;
};

#endif
