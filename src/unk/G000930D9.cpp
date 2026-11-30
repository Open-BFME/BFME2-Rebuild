// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
#include <string.h>
#include "WWMath/Vector3.h"
// object=G000930D9 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x000930D9 size=7 name=?get@Rva000930D9ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000930E0 size=106 name=?Float_To_Int_Floor@WWMath@@SAHABM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Int WWMath::Float_To_Int_Floor(const Real &value)
{
	int bits;
	memcpy(&bits, &value, sizeof(bits));
	int sign = bits >> 31;
	bits &= 0x7fffffff;
	int exponent = (bits >> 23) - 127;
	int exponentSign = ~(exponent >> 31);
	int integerMask = (1 << (31 - exponent)) - 1;
	int mantissa = bits & ((1 << 23) - 1);
	int result = ((static_cast<unsigned int>(mantissa | (1 << 23)) << 8) >> (31 - exponent));
	result = ((result & exponentSign) ^ sign)
		+ ((!((mantissa << 8) & integerMask) & (exponentSign ^ ((bits - 1) >> 31))) & sign);
	return result;
}
// FUNCTION: BFME2 0x0009314A size=24 name=?GetTranslationVector@Matrix4D@@QBEAAVCoord3D@@AAU2@@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
