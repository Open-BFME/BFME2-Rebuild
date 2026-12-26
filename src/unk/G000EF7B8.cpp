// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000EF7B8 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WW3D2/Shadow.h"

// FUNCTION: BFME2 0x000EF7B8 size=190 name=?rva000EF7B8@Rva000EF7B8Texture@@UAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EF876 size=5 name=?rva000EF876@Rva000EF876@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EF87B size=38 name=?Set_Texture@TerrainTextureClass@@QAEXPAVTextureClass@@@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EF9A3 size=5 name=?rva000EF9A3@@YAHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int rva000EF9A3(int, int value)
{
	return value;
}
// FUNCTION: BFME2 0x000EF9A8 size=6 name=?getHeader@Rva000EF9A8@@QBEPAUGapStringHeader@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EF9AE size=20 name=?setLength@Rva000EF9A8@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EF9C2 size=13 name=??0HashableClass@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EF9CF size=7 name=??1HashableClass@@UAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EFA05 size=9 name=?get@Rva000EFA05CmpBoolField@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EFA2B size=10 name=?rva000EFA2B@Rva000EFA2BHandle@@QAEPAURva000EFA2BTarget@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EFA35 size=25 name=?pick@Rva007B7CC0Pick@@QAEPAURva007B7CC0Target@@E@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EFA4E size=132 name=?initialize@Rva000EFA4E@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void ShadowBase::initialize()
{
    m_enabled = true;
    m_invisible = false;
    m_position = Coord3D(0.0f, 0.0f, 0.0f);
    m_direction = Coord3D(0.0f, 0.0f, 1.0f);
    m_angle = 0.0f;

    m_diffuse = -1;
    m_color = 0xFFFFFFFF;
    m_opacity = 255;
    m_unknown30 = true;
    m_type = 0;

    m_fadeWords[0] = 0;
    m_fadeWords[1] = 0xFFFFFFFF;
    m_fadeWords[2] = 0;
    m_fadeWords[3] = 0;
    m_fadeWords[4] = 0;
    m_fadeWords[5] = 0;
    m_fadeWords[6] = 0;
    m_fadeWords[7] = 0;
}

// FUNCTION: BFME2 0x000EFAEE size=31 name=?rva000EFAEE@Rva000EFAEE@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EFB0D size=7 name=?get@Rva000EFB0DFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EFB14 size=27 name=?rva000EFB14@W3DBufferManager@@QAEPAXPAXH@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000EFB2F size=15 name=?prepend@Rva000EFB2FList@@QAEXPAURva000EFB2FNode@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
