// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0010404E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0010404E size=43 name=?Rva0010404EPairEqual@@YAHPBM0@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva0010404EPairEqual(const float *a, const float *b)
{
    return a[0] == b[0] && a[1] == b[1];
}

// FUNCTION: BFME2 0x00104079 size=53 name=?Rva00104079PairDiffers@@YA_NPBM0@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool Rva00104079PairDiffers(const float *a, const float *b)
{
    int same = a[0] == b[0] && a[1] == b[1];
    return !(unsigned char)same;
}

// FUNCTION: BFME2 0x001040F1 size=22 name=?apply@Rva0079D070Apply@@QAEPAV1@PAHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
