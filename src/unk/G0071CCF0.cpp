// cl: /O2
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0071CCF0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.

// FUNCTION: BFME2 0x0071CCF0 size=51 name=?Find_POT@@YAHH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int Find_POT(int value)
{
    int highest_bit = 0;
    int bit_count = 0;

    for (int bit = 0; value; ++bit) {
        if (value & 1) {
            highest_bit = bit;
            ++bit_count;
        }
        value >>= 1;
    }

    if (bit_count < 2) {
        return 1 << highest_bit;
    }
    return 1 << (highest_bit + 1);
}

// FUNCTION: BFME2 0x0071CD30 size=45 name=?Find_POT_Log2@@YAII@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int Find_POT_Log2(unsigned int value)
{
    int highest_bit = 0;
    int bit_count = 0;

    for (int bit = 0; value; ++bit) {
        if (value & 1) {
            highest_bit = bit;
            ++bit_count;
        }
        value >>= 1;
    }

    if (bit_count < 2) {
        return highest_bit;
    }
    return highest_bit + 1;
}

// FUNCTION: BFME2 0x0071CD60 size=175 name=?rotate_vectors@Rva0071CD60MatrixArrayRotate@@QBEXPBVVector3@@PAV2@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
