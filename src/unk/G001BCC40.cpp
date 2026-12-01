// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001BCC40 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x001BCC40 size=36 name=_VP6_StartEncode evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001BCC70 size=114 name=_VP6_StopEncode evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001BCCF0 size=145 name=_VP6_EncodeBool evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001BCD90 size=133 name=_VP6_EncodeBoolOne evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001BCE20 size=129 name=_VP6_EncodeBoolZero evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001BCEB0 size=47 name=_VP6_EncodeBool2 evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001BCEE0 size=81 name=_VP6_StartDecode evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001BCF40 size=40 name=_VP6_bitread evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x001BCF80 size=60 name=_InitHeaderBuffer evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include "VP6/VP6Coder.h"

extern "C" void VP6_StartEncode(BoolEncoder *encoder, unsigned char *buffer)
{
    encoder->lowValue = 0;
    encoder->range = 255;
    encoder->count = 0;
    encoder->bitCount = -24;
    encoder->buffer = buffer;
    encoder->position = 0;
}

extern "C" void InitHeaderBuffer(HeaderBuffer *header, const unsigned char *data)
{
    header->data = data;
    header->word = (((((data[0] << 8) + data[1]) << 8) + data[2]) << 8) + data[3];
    header->bitsLeft = 32;
    header->position = 4;
}
