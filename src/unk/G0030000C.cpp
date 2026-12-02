#include "Common/Region3D.h"
#include "Common/ICoord2D.h"
#include "Common/Coord2D.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0030000C name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0030000C size=5 name=?setBit2@Rva0030000CFields@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00300011 size=4 name=?get@Rva00300011ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00300015 size=12 name=?elementAddressBits@Rva00300015@@QBEII@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00300021 size=84 name=?test@Rva00300021Flags@@QBE_NPBURva00300021Argument@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00300075 size=64 name=?ParseWorldDictDataChunk@@YA_NAAVDataChunkInput@@PAUDataChunkInfo@@PAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003000B5 size=65 name=?getExtent@@YAXPAURegion3D@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003000F6 size=23 name=?Rva003000F6Get@@YAH_N0@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030010D size=192 name=?findDrawPositions@@YAXHHHHURegion3D@@PAUICoord2D@@1@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

void findDrawPositions(Int startX, Int startY, Int width, Int height, Region3D extent, ICoord2D *ul, ICoord2D *lr)
{
	Real ratioWidth = extent.width() / (width * 1.0f);
	Real ratioHeight = extent.height() / (height * 1.0f);
	Coord2D radar;

	if (ratioWidth >= ratioHeight)
	{
		radar.x = extent.width() / ratioWidth;
		radar.y = extent.height() / ratioWidth;
		ul->x = 0;
		ul->y = (height - radar.y) / 2.0f;
		lr->x = radar.x;
		lr->y = height - ul->y;
	}
	else
	{
		radar.x = extent.width() / ratioHeight;
		radar.y = extent.height() / ratioHeight;
		ul->x = (width - radar.x) / 2.0f;
		ul->y = 0;
		lr->x = width - ul->x;
		lr->y = radar.y;
	}

	ul->x += startX;
	ul->y += startY;
	lr->x += startX;
	lr->y += startY;
}
// FUNCTION: BFME2 0x003001CD size=396 name=?positionStartSpotControls@@YAXPAVGameWindow@@0PAVCoord3D@@PAVMapMetaData@@QAPAV1@@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
