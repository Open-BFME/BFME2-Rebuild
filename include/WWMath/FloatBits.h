// FloatBits.h: a float and its bit pattern in one place, for WWMath's integer-mask routines.
// Target facts: HAnimComboClass::Normalize_Weights 0x00196CA0 clears the sign bit of a spilled float in place
// (`and byte [esp+1Bh],7Fh`). Going through FloatBitsPointer (WWMath/Vector3.h) loads it into a register instead.
#pragma once
#ifndef BFME2_FLOATBITS_H
#define BFME2_FLOATBITS_H

union FloatBits
{
	float number;
	int bits;
};

#endif
