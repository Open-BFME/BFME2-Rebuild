// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0030D111 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/GameType.h"
#include "Common/Rva0030D37BFlagWords.h"

// FUNCTION: BFME2 0x0030D111 size=304 name=?Rva0030D111Contains@@YA_NPAVRva0030D111Shape@@PBVCoord2D@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030D241 size=261 name=?Rva0030D241Intersect@@YA_NPAVRva0030D111Shape@@PBVCoord3D@@1PAU2@@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0030D37B size=10 name=?get@Rva0030D37BShrNAndField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Int Rva0030D37BShrNAndField::get() const
{
	return (m_bits >> 5) & 1;
}

// FUNCTION: BFME2 0x0030D385 size=10 name=?get@Rva0030D385ShrNAndField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Int Rva0030D385ShrNAndField::get() const
{
	return (m_bits >> 4) & 1;
}

// FUNCTION: BFME2 0x0030D38F size=5 name=?setBit1@Rva0030D38FFields@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0030D38FFields::setBit1()
{
	m_bits |= 2;
}

// FUNCTION: BFME2 0x0030D394 size=5 name=?setBit5@Rva0030D394Fields@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0030D394Fields::setBit5()
{
	m_bits |= 0x20;
}

// FUNCTION: BFME2 0x0030D399 size=5 name=?setBit3@Rva0030D399Fields@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0030D399Fields::setBit3()
{
	m_bits |= 8;
}

// FUNCTION: BFME2 0x0030D39E size=15 name=?initialize@Rva0030D39EWords@@QAEPAU1@K@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Rva0030D39EWords *Rva0030D39EWords::initialize(unsigned long value)
{
	m_first = 0;
	m_second = value;
	return this;
}
