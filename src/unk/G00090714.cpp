// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00090714 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include <new>
#include <string.h>

// FUNCTION: BFME2 0x00090714 size=23 name=?freeBlock@@YAXPAPAX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

// FUNCTION: BFME2 0x0009072B size=40 name=?Rva0009072BAlloc@@YAPAXHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void *Rva0009072BAlloc(int value, int size)
{
	int *block = static_cast<int *>(operator new[](size));
	memset(block, 0, size);
	block[1] = size;
	block[0] = value;
	return block;
}

// FUNCTION: BFME2 0x00090753 size=5 name=?enable@Rva00090753OneSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

// FUNCTION: BFME2 0x00090758 size=18 name=?virtualDispatch@Rva000C2A10Object@@QAEPAU1@PAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

// FUNCTION: BFME2 0x0009076A size=7 name=?rva0009076A@Rva0009076AOwner@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
