#pragma once
#include "Common/File.h"

class MemoryReadFile : public File
{
public:
	MemoryReadFile(char *data, int size);
	virtual int read(void *buffer, int bytes);
	virtual int write(const void *buffer, int bytes);
	virtual int seek(int offset, seekMode mode);
	virtual void nextLine(char *buffer, int bytes);
	virtual bool scanInt(int &value);
	virtual bool scanReal(float &value);
	virtual bool scanString(AsciiString &value);
	virtual char *readEntireAndClose();
	virtual File *convertToRAMFile();

protected:
	char *m_data;
	int m_size;
	int m_pos;
};
