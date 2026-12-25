// platformsdk
// cl: /O2 /GS
// cl-arch: x87

#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#include "nbench/emfloat.h"

static long randw[2];
static int mem_array_count;

int RemoveMemArray(unsigned char *adj_addr, unsigned char **true_addr);

/* The benchmark passes the value in ECX and the shift count in EDX. */
void __fastcall StickyShiftRightMant(InternalFPF *value, int count);

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O006B89A0 name-evidence=L
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x006B8950 size=72 name=?randnum@@YAJJ@Z evidence=N:ledger tier=B hypothesis:mm1-neighbour-shared-data

// FUNCTION: BFME2 0x006B89A0 size=59 name=?bfmeRandom@@YAHH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
int bfmeRandom(int limit)
{
	long temp = (randw[0] * 254754 + randw[1] * 529562) % 999563;
	randw[1] = randw[0];
	randw[0] = temp;
	return randw[0] % limit;
}

// FUNCTION: BFME2 0x006B89E0 size=65 name=?abs_randwc@@YAKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
unsigned long abs_randwc(unsigned long limit)
{
	long temp = (randw[0] * 254754 + randw[1] * 529562) % 999563;
	long value;
	randw[1] = randw[0];
	randw[0] = temp;
	value = randw[0] % (long)limit;
	if (value < 0)
		value = -value;
	return value;
}

// FUNCTION: BFME2 0x006B8A40 size=11 name=?InitMemArray@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void InitMemArray(void)
{
	mem_array_count = 0;
}
// FUNCTION: BFME2 0x006B8A50 size=45 name=?Rva008791B0Add@@YAHPAX0@Z evidence=?:placeholder tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8A80 size=96 name=?Rva008791E0Remove@@YAHPAXPAPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8AE0 size=44 name=?probeFile@@YAXPBDPAH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8B10 size=37 name=?Rva00879270FileProbeStatus@@YAPAXPBDPAH@Z evidence=?:placeholder tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8B40 size=25 name=?Rva008792A0CloseFile@@YAXPAXPAPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-libs-upstream-path
void CloseFile(FILE *fhandle, int *errorcode)
{
	fclose(fhandle);
	*errorcode = 0;
}
// FUNCTION: BFME2 0x006B8B60 size=90 name=?readfile@@YAXPAUFILE@@KKPAXPAH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void readfile(FILE *fhandle, unsigned long offset, unsigned long nbytes, unsigned char *buffer, int *errorcode)
{
	*errorcode = 0;
	if (fseek(fhandle, (long)offset, SEEK_SET) == -1)
	{
		*errorcode = 14;
		return;
	}
	if (fread(buffer, 1, nbytes & 0xFFFF, fhandle) != (nbytes & 0xFFFF))
		*errorcode = 11;
}
// FUNCTION: BFME2 0x006B8BC0 size=90 name=?writefile@@YAXPAUFILE@@KKPAXPAH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void writefile(FILE *fhandle, unsigned long offset, unsigned long nbytes, unsigned char *buffer, int *errorcode)
{
	*errorcode = 0;
	if (fseek(fhandle, (long)offset, SEEK_SET) == -1)
	{
		*errorcode = 14;
		return;
	}
	if (fwrite(buffer, 1, nbytes & 0xFFFF, fhandle) == (nbytes & 0xFFFF))
		*errorcode = 12;
}
// FUNCTION: BFME2 0x006B8C20 size=8 name=?ErrorExit@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void ErrorExit(void)
{
	exit(1);
}
// FUNCTION: BFME2 0x006B8C40 size=11 name=?Rva008793B0@@YAHH@Z evidence=?:placeholder tier=B hypothesis:mm1-libs-upstream-path
unsigned long StopStopwatch(unsigned long startticks)
{
	return clock() - startticks;
}
// FUNCTION: BFME2 0x006B8C50 size=15 name=?rva008793c0@@YAII@Z evidence=?:placeholder tier=B hypothesis:mm1-libs-upstream-path
unsigned long TicksToSecs(unsigned long tickamount)
{
	return tickamount / 1000;
}
// FUNCTION: BFME2 0x006B8C60 size=25 name=?bfmeScale@@YANI@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
double bfmeScale(unsigned int ticks)
{
	return (double)ticks * 0.001;
}
// FUNCTION: BFME2 0x006B8C80 size=204 name=?AllocateMemory@@YAPAXKPAH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8D50 size=58 name=?FreeMemory@@YAXPAXPAH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void FreeMemory(unsigned char *mempointer, int *errorcode)
{
	if (RemoveMemArray(mempointer, &mempointer))
	{
		*errorcode = 3;
		return;
	}
	free(mempointer);
	*errorcode = 0;
}
// FUNCTION: BFME2 0x006B8D90 size=23 name=?SetInternalFPFZero@@YAXPAUInternalFPF@@E@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void SetInternalFPFZero(InternalFPF *dest, unsigned char sign)
{
	int i;

	dest->type = IFPF_IS_ZERO;
	dest->sign = sign;
	dest->exp = MIN_EXP;
	for (i = 0; i < INTERNAL_FPF_PRECISION; i++)
		dest->mantissa[i] = 0;
}

// FUNCTION: BFME2 0x006B8DB0 size=23 name=?SetInternalFPFInfinity@@YAXPAUInternalFPF@@E@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8DD0 size=31 name=?SetInternalFPFNaN@@YAXPAUInternalFPF@@@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8DF0 size=35 name=?IsMantissaZero@@YAHPAG@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8E20 size=34 name=?Add16Bits@@YAXPAG0GG@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8E50 size=34 name=?Sub16Bits@@YAXPAG0GG@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8E80 size=129 name=?ShiftMantLeft1@@YAXPAG0@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8F10 size=187 name=?ShiftMantRight1@@YAXPAG0@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8FD0 size=83 name=?StickyShiftRightMant@@YAXPAUInternalFPF@@H@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B9030 size=43 name=?normalize@@YAXPAUInternalFPF@@@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B9060 size=51 name=?denormalize@@YAXPAUInternalFPF@@H@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B90A0 size=81 name=?RoundInternalFPF@@YAXPAUInternalFPF@@@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void RoundInternalFPF(InternalFPF *value)
{
	if (value->type == IFPF_IS_NORMAL || value->type == IFPF_IS_SUBNORMAL)
	{
		int shift = value->exp - MIN_EXP;

		if (shift < 0)
		{
			shift = -shift;
			if (shift >= INTERNAL_FPF_PRECISION * 16)
				SetInternalFPFZero(value, value->sign);
			else
			{
				value->exp += shift;
				StickyShiftRightMant(value, shift);
			}
		}

		/* Discard the guard, round and sticky bits. */
		if (value->type != IFPF_IS_ZERO)
			value->mantissa[INTERNAL_FPF_PRECISION - 1] &= 0xFFF8;
	}
}

// FUNCTION: BFME2 0x006B9100 size=131 name=?choose_nan@@YAXPAUInternalFPF@@00H@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B9190 size=840 name=?AddSubInternalFPF@@YAXEPAUInternalFPF@@00@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B9510 size=672 name=?MultiplyInternalFPF@@YAXPAUInternalFPF@@00@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B97F0 size=740 name=?DivideInternalFPF@@YAXPAUInternalFPF@@00@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B9B20 size=106 name=?Int32ToInternalFPF@@YAXJPAUInternalFPF@@@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B9B90 size=170 name=?SetupCPUEmFloatArrays@@YAXPAUInternalFPF@@00K@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B9C40 size=220 name=?DoEmFloatIteration@@YAKPAUInternalFPF@@00KK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
