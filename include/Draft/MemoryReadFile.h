// MemoryReadFile: a File over a caller-owned memory block.
// Retail read 0x006020F0 treats +0x14 as the data, +0x18 as the size and
// +0x1C as the cursor.
#pragma once
#include "Common/File.h"

class MemoryReadFile : public File
{
public:
	virtual int read(void *buffer, int bytes);	// slot 3
	virtual char *readEntireAndClose();			// slot 13

protected:
	char *m_data;	// 0x14
	int m_size;		// 0x18
	int m_pos;		// 0x1C
};
