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

namespace InGameToggleStanceCommandButton
{
class Impl;
}

class Gen_004b2190
{
public:
	int bfmeEquals(const Gen_004b2190 *other) const;

	char m_reserved[4];
	InGameToggleStanceCommandButton::Impl *m_owner;
	int m_stance;
};

#endif
