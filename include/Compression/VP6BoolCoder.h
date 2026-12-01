#pragma once

struct BoolEncoder
{
	unsigned int lowvalue;
	unsigned int range;
	unsigned int value;
	int count;
	unsigned int pos;
	unsigned char *buffer;
	unsigned int reserved;
	unsigned int cost;
};

struct HeaderBuffer
{
	const unsigned char *buffer;
	unsigned int value;
	int bits;
	int bytes;
};
