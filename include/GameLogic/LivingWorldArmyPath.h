// The path a War of the Ring army follows. LivingWorldArmy moves its last node
// and then reads that position back.
#pragma once

#include "Common/Vector.h"

class LivingWorldRegion;

struct Rva00538CEFPair
{
	float x;
	float y;
};

// Sixteen-byte record, from the element shift in the size computation.
struct LivingWorldArmyPathNode
{
	int m_unk0x00;
	Rva00538CEFPair m_position; // +0x04
	int m_regionID; // +0x0C, the index of a region lookup
};

class Rva00538CEF
{
public:
	LivingWorldRegion *rva00538CEF(); // region of the last node
	bool rva00538D17(Rva00538CEFPair *position); // last node position
	void rva00538D3B(int arg);
	void rva00538DC1(const Rva00538CEFPair *position, int arg); // moves the last node

	_STL::vector<LivingWorldArmyPathNode> m_nodes; // +0x00
};
