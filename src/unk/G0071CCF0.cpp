// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// cl: /O2
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0071CCF0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0071CCF0 size=51 name=?Find_POT@@YAHH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int Find_POT(int val)
{
	// clear out the recorded position and the recorded count
	int recpos = 0;
	int reccnt = 0;

	// walk through the value shifting off bits and record the
	// position of the highest bit, and whether we have found
	// more than one bit.
	for (int lp = 0; val; lp++) {
		if (val & 1) {
			recpos = lp;
			reccnt++;
		}
		val >>= 1;
	}
	// if we have not found more than one bit then the number
	// was the power of two so return it.
	if (reccnt < 2) {
		return( 1 << recpos);
	}
	// if we found more than one bit, then the number needs to
	// be rounded up to the next highest power of 2.
	return( 1 << (recpos + 1));
}

// FUNCTION: BFME2 0x0071CD30 size=45 name=?Find_POT_Log2@@YAII@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int Find_POT_Log2(unsigned int val)
{
	// clear out the recorded position and the recorded count
	int recpos = 0;
	int reccnt = 0;

	// walk through the value shifting off bits and record the
	// position of the highest bit, and whether we have found
	// more than one bit.
	for (int lp = 0; val; lp++) {
		if (val & 1) {
			recpos = lp;
			reccnt++;
		}
		val >>= 1;
	}
	// if we have not found more than one bit then the number
	// was the power of two so return it.
	if (reccnt < 2) {
		return recpos;
	}
	// if we found more than one bit, then the number needs to
	// be rounded up to the next highest power of 2.
	return recpos + 1;
}

// FUNCTION: BFME2 0x0071CD60 size=175 name=?rotate_vectors@Rva0071CD60MatrixArrayRotate@@QBEXPBVVector3@@PAV2@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
