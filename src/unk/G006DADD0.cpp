// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G006DADD0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.


#include "Apt/DogmaAllocator.h"

// FUNCTION: BFME2 0x006DADD0 size=22 name=?Init@_DOGMA_MemPool@@QAEXPAU1@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void _DOGMA_MemPool::Init(_DOGMA_MemPool *next, unsigned int size)
{
	field08 = field04 = size - 15;
	mpNext = next;
}

// FUNCTION: BFME2 0x006DADF0 size=13 name=?CanFitBytes@_DOGMA_MemPool@@QBE_NI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool _DOGMA_MemPool::CanFitBytes(unsigned int size) const
{
	return size <= field08;
}

// FUNCTION: BFME2 0x006DAE00 size=28 name=?AllocateBytes@_DOGMA_MemPool@@QAEPAXI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006DAE20 size=7 name=?get@Rva006DAE20BinarySubField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006DAE30 size=26 name=?isSet@Rva006DAE30Table@@QAE_NI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
