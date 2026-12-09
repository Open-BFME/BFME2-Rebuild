// A two-word record the stance button code builds from a referenced value and a value.
#pragma once
#ifndef BFME2_TOGGLESTANCEPAIR_H
#define BFME2_TOGGLESTANCEPAIR_H

struct Rva00567B59Pair
{
	int m_first;
	int m_second;
};

void makePair(Rva00567B59Pair *out, const int *first, int second);

#endif
