// A strategic map region's Apt label and the setters that refresh its clip.
#pragma once

#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

class Image;

namespace StrategicHUD
{
void SetRegionNameString(unsigned int level, const AsciiString &name, const UnicodeString &text);
}

// The label's movie level, clip name, image and name text. The setters below share
// this layout; each is still known only under its own placeholder class.
class Rva005D3731
{
protected:
	unsigned int m_level;
	AsciiString m_name;
	AptCallbackAdders m_images;
	const Image *m_image;
	UnicodeString m_text;
	bool m_visible;
};

class Rva005D3776 : public Rva005D3731
{
public:
	void rva005D3776(const Image *image);
};

class Rva005D37F1 : public Rva005D3731
{
public:
	void rva005D37F1(bool visible);
};

class Rva005D3846 : public Rva005D3731
{
public:
	void rva005D3846(const UnicodeString &text);
};
