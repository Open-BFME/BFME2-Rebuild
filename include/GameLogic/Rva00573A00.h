// Rva00573A00.h: an object that stores a world position and keeps its height on
// the terrain. Original name not recovered. Only the members that
// rva00573A00 touches are described.
#pragma once
#ifndef BFME2_RVA00573A00_H
#define BFME2_RVA00573A00_H

#include "Common/Coord3D.h"

class Rva00573A00
{
public:
	void rva00573A00(const Coord3D *pos);

private:
	UnsignedByte m_unknown[0x30];
	Coord3D m_position;
};

#endif
