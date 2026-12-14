// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#ifndef BFME2_GDIFILESTREAM_H
#define BFME2_GDIFILESTREAM_H

#include "GameClient/WorldHeightMap.h"
#include "Common/File.h"

/// Reads a terrain texture through the game's file system.
class GDIFileStream : public InputStream
{
protected:
	File *m_file;
public:
	GDIFileStream(File *pFile) : m_file(pFile) {}
	virtual Int read(UnsignedByte *pData, Int numBytes) { return m_file->read(pData, numBytes); }
};

#endif
