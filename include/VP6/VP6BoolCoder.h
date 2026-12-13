#pragma once

struct VP6BoolEncoder
{
	unsigned int low;
	unsigned int range;
	unsigned int count;
	int bitsLeft;
	unsigned int bytesOut;
	unsigned char *buffer;
};

struct VP6BoolDecoder
{
	const unsigned char *buffer;
	unsigned int value;
	int bitCount;
	int bytesRead;
};
