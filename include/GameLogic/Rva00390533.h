// Rva00390533.h: a condition query of the physics module. Target facts: callers take the
// receiver from Object+0x25C (m_physics); rva00390533 0x00390533 reads its Object at +0x08,
// tests condition 3*32+31 (Object+0x118 bit 31) and then 2*32+8 (Object+0x114 bit 8),
// answering true when either is set. The map still lists it under a class of its own.
#pragma once
#ifndef BFME2_RVA00390533_H
#define BFME2_RVA00390533_H

#include "GameLogic/Module/PhysicsBehavior.h"

class Rva00390533 : public PhysicsBehavior
{
public:
	Bool rva00390533();
};

#endif
