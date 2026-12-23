// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#include "Common/GameType.h"
#include "WW3D2/TextureAsset.h"
#include "WW3D2/W3DRadarResetSurface.h"

// The base constructor clears seven position and size words and stores
// the format after a floating point scale. The swap slot precedes deletion.
class VideoBuffer
{
public:
	enum Type { TYPE_UNKNOWN, TYPE_R8G8B8, TYPE_X8R8G8B8, TYPE_R5G6B5, TYPE_X1R5G5B5, TYPE_A8R8G8B8 };
	virtual void bfmeSwapBits() = 0;
	virtual ~VideoBuffer();

protected:
	UnsignedInt m_xPos, m_yPos;
	UnsignedInt m_width, m_height;
	UnsignedInt m_textureWidth, m_textureHeight;
	UnsignedInt m_pitch;
	Real m_unk20;
	Int m_format;
	Bool m_unk28;
};

// The surface record initialized at +44 has two handles and flags.
// Its constructor clears the last three words and test reads bit 2 of the last.
class Rva000724AE
{
	unsigned char m_unk00[8];
	TextureAsset m_texture;
	W3DRadarResetSurface m_surface;
	UnsignedInt m_unk10;
};

class W3DVideoBuffer : public VideoBuffer
{
public:
	W3DVideoBuffer(int format);
	virtual void bfmeSwapBits();
	virtual ~W3DVideoBuffer();

private:
	// The constructor initializes one surface record and points both
	// cursors at it. The swap operation exchanges those cursors.
	Rva000724AE m_unk2C;
	Rva000724AE *m_unk40;
	Rva000724AE *m_unk44;
	Bool m_unk48, m_unk49, m_unk4A;
};

typedef char VideoBufferSize[(sizeof(VideoBuffer) == 44) ? 1 : -1];
typedef char W3DVideoBufferSize[(sizeof(W3DVideoBuffer) == 76) ? 1 : -1];
