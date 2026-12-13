// MemoryWriteFile: a File that grows a heap block as data is written to it.
// Retail write 0x006021CA treats +0x14 as the data, +0x18 as the size,
// +0x1C as the cursor and +0x20 as the capacity.
#pragma once
#include "Common/File.h"

class MemoryWriteFile : public File
{
public:
	virtual int write(const void *buffer, int bytes);	// slot 4

protected:
	char *m_data;		// 0x14
	unsigned int m_size;	// 0x18
	unsigned int m_pos;	// 0x1C
	unsigned int m_capacity;	// 0x20
};
