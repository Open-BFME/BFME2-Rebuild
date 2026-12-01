#include "WW3D2/BFME2MotionChannel.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001B2DC4 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x001B2DC4 size=104 name=?rva001B2DC4@Rva001B2DC4@@QAEII@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
unsigned int BFME2Encoding0MotionChannel::Find_Time_Code_Index(unsigned int frame)
{
	const unsigned int mask = 0xFFFF7FFF;
	unsigned short *codes = TimeCodes;
	if (frame <= (codes[0] & mask)) {
		return 0;
	}
	unsigned int last = Count;
	if (frame >= (codes[last - 1] & mask)) {
		return last - 1;
	}
	int low = 0;
	int high = last - 2;
	for (;;) {
		int mid = (high + low) / 2;
		if (frame < (codes[mid] & mask)) {
			high = mid;
		} else if (frame < (codes[mid + 1] & mask)) {
			return mid;
		} else if (mid ^ low) {
			low = mid;
		} else {
			low++;
		}
	}
}
