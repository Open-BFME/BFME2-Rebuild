#pragma once

struct BoolEncoder
{
    unsigned int lowValue;
    int range;
    int count;
    int bitCount;
    int position;
    unsigned char *buffer;
};

struct HeaderBuffer
{
    const unsigned char *data;
    unsigned int word;
    int bitsLeft;
    int position;
};
