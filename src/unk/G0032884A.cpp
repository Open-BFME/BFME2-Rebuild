// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0032884A name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
extern int s_arrayStorage;
extern int s_activeCount;

// FUNCTION: BFME2 0x0032884A size=159 name=?GadgetButtonSetAltSound@@YAXPAVGameWindow@@VAsciiString@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00328A5F size=6 name=?Rva00328A5FGet@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00328A5FGet()
{
	return (int)&s_arrayStorage;
}

// FUNCTION: BFME2 0x00328A65 size=6 name=?Rva00328A65Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00328A65Get()
{
	return s_activeCount;
}

// FUNCTION: BFME2 0x00328A6B size=10 name=?Rva00328A6B@@YAXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00328A6B(int count)
{
	s_activeCount = count;
}

// FUNCTION: BFME2 0x00328A83 size=7 name=?get@Rva00328A83PtrChaseField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
