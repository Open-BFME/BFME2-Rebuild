// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001101D7 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x001101D7 size=462 name=?Rva001101D7Draw@@YIXPAXPAURva001101D7@@ABUV2@@2MK@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001103D6 size=118 name=?stencil@Rva00785FD0Renderer@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00110611 size=1773 name=?bfmeEnd982C@BfmeHub982@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00110CFE size=705 name=?rva00110CFE@W3DAptRenderer@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00110FBF size=613 name=?rva00110FBF@Rva00785FD0Renderer@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00111224 size=238 name=?BeginTriangleList@W3DAptRenderer@@QAIPAXH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00111312 size=7 name=?rva00111312@BfmeHub982@@QAIPAXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00111319 size=969 name=?bfmeBegin982C@BfmeHub982@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001116E7 size=67 name=?rva001116E7@@YAGPBE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

unsigned short PackRGB555(const unsigned char* rgb)
{
    int scale = 256;
    int r = ((rgb[2] + 1) * 31) / scale;
    int g = ((rgb[1] + 1) * 31) / scale;
    int b = ((rgb[0] + 1) * 31) / scale;
    return (unsigned short)((((r << 5) | g) << 5) | b);
}
