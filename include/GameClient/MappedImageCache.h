#pragma once

#include "Common/AsciiString.h"

class Image;
class INI;
class INIParserRegistration;

class MappedImageCache
{
public:
	virtual ~MappedImageCache();
	virtual void rva005EFFA6(INI *ini);
	const Image *rva005F0152(int index);

private:
	INIParserRegistration *m_registration;
	AsciiString m_typeImageNames[5];
	AsciiString m_structureImageNames[8];
	const Image *m_typeImages[5];
	const Image *m_structureImages[5];
};

typedef char MappedImageCacheSizeCheck[sizeof(MappedImageCache) == 100 ? 1 : -1];
