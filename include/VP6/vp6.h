#ifndef VP6_VP6_H
#define VP6_VP6_H

struct PB_INSTANCE
{
    char pad0[0x244];
    unsigned char *thisFrameRecon;
};

struct PP_INSTANCE
{
    char pad0[0x6C];
    int interlacedMode;
    char pad1[0xC0 - 0x70];
    int deInterlaceMode;
    int addNoiseMode;
};

#endif
