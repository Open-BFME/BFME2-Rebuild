// Rva0006E27DWords.h: a three-word record whose initializer stores two words
// and clears the third. SIZE 0xC. Original name not recovered.
#pragma once
#ifndef BFME2_RVA0006E27DWORDS_H
#define BFME2_RVA0006E27DWORDS_H

class Rva0006E27DWords
{
public:
	Rva0006E27DWords *initialize(unsigned int first, unsigned int second);

private:
	unsigned int m_first;	// +0x0
	unsigned int m_second;	// +0x4
	unsigned int m_third;	// +0x8 cleared by initialize
};

#endif
