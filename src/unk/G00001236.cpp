// platformsdk
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00001236 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/FXParticleSystem.h"

// FUNCTION: BFME2 0x00001236 size=10 name=??0EventModuleInfo@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
FXParticleSystem::EventModuleInfo::EventModuleInfo() : m_flag0(true), m_flag1(true)
{
}

// FUNCTION: BFME2 0x00001240 size=15 name=??4EventModuleInfo@FXParticleSystem@@QAEAAV01@ABV01@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an out-of-line copy of the implicit assignment; taking its address emits it.
FXParticleSystem::EventModuleInfo &(FXParticleSystem::EventModuleInfo::*EventModuleInfoAssign)(const FXParticleSystem::EventModuleInfo &) = &FXParticleSystem::EventModuleInfo::operator=;

// FUNCTION: BFME2 0x00001272 size=6 name=?GetSnapshotName@ParticleSystemInfo@FXParticleSystem@@UAEPBDXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
const char *FXParticleSystem::ParticleSystemInfo::GetSnapshotName()
{
	return "FXParticleSystemInfo";
}

// FUNCTION: BFME2 0x00001278 size=25 name=?setUV@ParticleSystemTemplate@FXParticleSystem@@QAEXPBURegion2D@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::ParticleSystemTemplate::setUV(const Region2D *uv)
{
	if (uv)
		m_uv = *uv;
}

// Retail keeps the out-of-line copies of these GDI+ inlines in this unit.
// The common base keeps the member pointers one word wide and avoids dynamic initialization.
#include <windows.h>
#include <gdiplus.h>

// FUNCTION: BFME2 0x00001291 size=18 name=?SetStatus@Graphics@Gdiplus@@IBE?AW4Status@2@W432@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000012A3 size=15 name=??1Image@Gdiplus@@UAE@XZ evidence=L:vendored=gdiplus-1.0 tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000012B2 size=36 name=?GetWidth@Image@Gdiplus@@QAEIXZ evidence=L:vendored=gdiplus-1.0 tier=B hypothesis:mm1-gap-unit
typedef UINT (Gdiplus::GdiplusBase::*ImageDimensionMethod)();
extern const ImageDimensionMethod ImageGetWidth = static_cast<ImageDimensionMethod>(&Gdiplus::Image::GetWidth);
// FUNCTION: BFME2 0x000012D6 size=36 name=?GetHeight@Image@Gdiplus@@QAEIXZ evidence=L:vendored=gdiplus-1.0 tier=B hypothesis:mm1-gap-unit
extern const ImageDimensionMethod ImageGetHeight = static_cast<ImageDimensionMethod>(&Gdiplus::Image::GetHeight);
// FUNCTION: BFME2 0x000012FA size=32 name=?GetPixelFormat@Image@Gdiplus@@QAEHXZ evidence=L:vendored=gdiplus-1.0 tier=B hypothesis:mm1-gap-unit
typedef Gdiplus::PixelFormat (Gdiplus::GdiplusBase::*ImageGetPixelFormatMethod)();
extern const ImageGetPixelFormatMethod ImageGetPixelFormat = static_cast<ImageGetPixelFormatMethod>(&Gdiplus::Image::GetPixelFormat);
// FUNCTION: BFME2 0x0000131A size=36 name=?GetPaletteSize@Image@Gdiplus@@QAEHXZ evidence=L:vendored=gdiplus-1.0 tier=B hypothesis:mm1-gap-unit
typedef INT (Gdiplus::GdiplusBase::*ImageGetPaletteSizeMethod)();
extern const ImageGetPaletteSizeMethod ImageGetPaletteSize = static_cast<ImageGetPaletteSizeMethod>(&Gdiplus::Image::GetPaletteSize);
// FUNCTION: BFME2 0x0000133E size=34 name=?GetPalette@Image@Gdiplus@@QAE?AW4Status@2@PAUColorPalette@2@H@Z evidence=L:vendored=gdiplus-1.0 tier=B hypothesis:mm1-gap-unit
typedef Gdiplus::Status (Gdiplus::GdiplusBase::*ImageGetPaletteMethod)(Gdiplus::ColorPalette *, INT);
extern const ImageGetPaletteMethod ImageGetPalette = static_cast<ImageGetPaletteMethod>(&Gdiplus::Image::GetPalette);
// FUNCTION: BFME2 0x00001360 size=8 name=?takeBits@Rva00001360Bits@@QAEIXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00001368 size=58 name=??0Bitmap@Gdiplus@@QAE@PBGH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000013A2 size=57 name=??0Bitmap@Gdiplus@@QAE@HHHHPAE@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000013DB size=42 name=?LockBits@Bitmap@Gdiplus@@QAE?AW4Status@2@PBVRect@2@IHPAVBitmapData@2@@Z evidence=L:vendored=gdiplus-1.0 tier=B hypothesis:mm1-gap-unit
typedef Gdiplus::Status (Gdiplus::GdiplusBase::*BitmapLockBitsMethod)(const Gdiplus::Rect *, UINT, Gdiplus::PixelFormat, Gdiplus::BitmapData *);
extern const BitmapLockBitsMethod BitmapLockBits = static_cast<BitmapLockBitsMethod>(&Gdiplus::Bitmap::LockBits);
// FUNCTION: BFME2 0x00001405 size=30 name=?UnlockBits@Bitmap@Gdiplus@@QAE?AW4Status@2@PAVBitmapData@2@@Z evidence=L:vendored=gdiplus-1.0 tier=B hypothesis:mm1-gap-unit
typedef Gdiplus::Status (Gdiplus::GdiplusBase::*BitmapUnlockBitsMethod)(Gdiplus::BitmapData *);
extern const BitmapUnlockBitsMethod BitmapUnlockBits = static_cast<BitmapUnlockBitsMethod>(&Gdiplus::Bitmap::UnlockBits);
// FUNCTION: BFME2 0x00001423 size=34 name=??_H@YGXPAXIHP6EPAX0@Z@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00001445 size=22 name=?roundedProductStride@@YAJJJ@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
long roundedProductStride(long width, long bitsPerPixel)
{
	const unsigned long bitCount = static_cast<unsigned long>(width) * static_cast<unsigned long>(bitsPerPixel);
	const long roundedBits = static_cast<long>(bitCount + 31UL);
	return (roundedBits / 32) * 4;
}
