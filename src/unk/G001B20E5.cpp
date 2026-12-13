// cl: /O1
// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#include "WW3D2/BFME2MotionChannel.h"
#include "WWMath/wwmath.h"
#include <new>

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001B20E5 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#define DEG_TO_RADF(x) ((x) * (WWMATH_PI / 180.0f))

#define FILTER_TABLE_SIZE (256)
#define FILTER_TABLE_GEN_START (16)
#define FILTER_TABLE_GEN_SIZE (FILTER_TABLE_SIZE - FILTER_TABLE_GEN_START)

// Shared with adaptive-delta decompression; defined beside the Zero Hour motion channels.
extern float filtertable[FILTER_TABLE_SIZE];

// FUNCTION: BFME2 0x001B20E5 size=83 name=?Rva001B20E5Init@@YA_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// The leading powers of ten are static data; the rest of the table follows a quarter sine.
bool Build_Filter_Table()
{
	float ratio = 0.0f;
	for (int i = 0; i < FILTER_TABLE_GEN_SIZE; i++, ratio += 1.0f) {
		filtertable[i + FILTER_TABLE_GEN_START] = 1.0f - WWMath::Sin(DEG_TO_RADF(ratio * (90.0f / (float)FILTER_TABLE_GEN_SIZE)));
	}
	return true;
}

// FUNCTION: BFME2 0x001B2138 size=22 name=??0BFME2StreamMotionChannel@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
BFME2StreamMotionChannel::BFME2StreamMotionChannel()
	: Data(0)
{
}

// FUNCTION: BFME2 0x001B214E size=26 name=??1BFME2StreamMotionChannel@@UAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
BFME2StreamMotionChannel::~BFME2StreamMotionChannel()
{
	::operator delete[](Data);
}
