// cl: /O2 /G6 /GS
// cl-arch: x87
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O006B38F0 name-evidence=L
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "nbench/emfloat.h"
#include "nbench/nbench1.h"

long randnum(long lngval);
unsigned long abs_randwc(unsigned long num);
unsigned char *AllocateMemory(unsigned long nbytes, int *errorcode);
void FreeMemory(unsigned char *mempointer, int *errorcode);
void MoveMemory(unsigned char *destination, unsigned char *source, unsigned long nbytes);
void ReportError(char *errorcontext, int errorcode);
void ErrorExit(void);
unsigned long StartStopwatch(void);
unsigned long StopStopwatch(unsigned long startticks);
unsigned long TicksToSecs(unsigned long tickamount);
double bfmeScale(unsigned int tickamount);
void SetupCPUEmFloatArrays(InternalFPF *abase, InternalFPF *bbase, InternalFPF *cbase, unsigned long arraysize);
unsigned long DoEmFloatIteration(InternalFPF *abase, InternalFPF *bbase, InternalFPF *cbase, unsigned long arraysize, unsigned long loops);

// FUNCTION: BFME2 0x006B38F0 size=106 name=?LoadNumArrayWithRand@@YAXPAJKI@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void LoadNumArrayWithRand(long *array, unsigned long arraysize, unsigned int numarrays)
{
	unsigned long i;
	long *darray;

	randnum(13);
	for (i = 0; i < arraysize; i++)
		array[i] = randnum(0);

	darray = array;
	while (--numarrays)
	{
		darray += arraysize;
		for (i = 0; i < arraysize; i++)
			darray[i] = array[i];
	}
}

// FUNCTION: BFME2 0x006B3960 size=54 name=?NumSift@@YAXPAJKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void NumSift(long *array, unsigned long i, unsigned long j)
{
	unsigned long k;
	long temp;

	while ((i + i) <= j)
	{
		k = i + i;
		if (k < j)
			if (array[k] < array[k + 1])
				++k;
		if (array[i] < array[k])
		{
			temp = array[k];
			array[k] = array[i];
			array[i] = temp;
			i = k;
		}
		else
			i = j + 1;
	}
}

// FUNCTION: BFME2 0x006B39A0 size=370 name=?LoadStringArray@@YAPAKPAEIPAKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static unsigned long *LoadStringArray(unsigned char *strarray, unsigned int numarrays, unsigned long *nstrings, unsigned long arraysize)
{
	unsigned char *tempsbase;
	unsigned long *optrarray;
	unsigned long *tempobase;
	unsigned long curroffset;
	int fullflag;
	unsigned char stringlength;
	unsigned char i;
	unsigned long j;
	unsigned int k;
	unsigned int l;
	int systemerror;

	randnum(13);
	*nstrings = 0;
	curroffset = 0;
	fullflag = 0;

	do
	{
		stringlength = (unsigned char)((1 + abs_randwc(76)) & 0xFF);
		if ((unsigned long)stringlength + curroffset + 1 >= arraysize)
		{
			stringlength = (unsigned char)((arraysize - curroffset - 1) & 0xFF);
			fullflag = 1;
		}
		*(strarray + curroffset) = stringlength;
		curroffset++;
		for (i = 0; i < stringlength; i++)
		{
			*(strarray + curroffset) = abs_randwc(0xFE);
			curroffset++;
		}
		*nstrings += 1;
	} while (fullflag == 0);

	k = 1;
	tempsbase = strarray;
	while (k < numarrays)
	{
		tempsbase += arraysize + 100;
		for (l = 0; l < arraysize; l++)
			tempsbase[l] = strarray[l];
		k++;
	}

	optrarray = AllocateMemory(*nstrings * sizeof(unsigned long) * numarrays, &systemerror);
	if (systemerror)
	{
		ReportError("CPU:Stringsort", systemerror);
		FreeMemory(strarray, &systemerror);
		ErrorExit();
	}

	curroffset = 0;
	for (j = 0; j < *nstrings; j++)
	{
		*(optrarray + j) = curroffset;
		curroffset += (unsigned long)(*(strarray + curroffset)) + 1;
	}

	k = 1;
	tempobase = optrarray;
	while (k < numarrays)
	{
		tempobase += *nstrings;
		for (l = 0; l < *nstrings; l++)
			tempobase[l] = optrarray[l];
		k++;
	}

	return optrarray;
}

// FUNCTION: BFME2 0x006B3B20 size=169 name=?stradjust@@YAXPAKPAEKKE@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void stradjust(unsigned long *optrarray, unsigned char *strarray, unsigned long nstrings, unsigned long i, unsigned char l)
{
	unsigned long nbytes;
	unsigned long j;
	int direction;
	unsigned char adjamount;

	direction = (int)l - (int)*(strarray + *(optrarray + i));
	adjamount = abs(direction);

	if (i == (nstrings - 1))
	{
		*(strarray + *(optrarray + i)) = l;
		return;
	}

	nbytes = *(optrarray + nstrings - 1) + (unsigned long)*(strarray + *(optrarray + nstrings - 1)) - *(optrarray + i + 1);
	MoveMemory(strarray + *(optrarray + i) + l + 1, strarray + *(optrarray + i + 1), nbytes + 1);

	for (j = i + 1; j < nstrings; j++)
		if (direction < 0)
			*(optrarray + j) = *(optrarray + j) - adjamount;
		else
			*(optrarray + j) = *(optrarray + j) + adjamount;

	*(strarray + *(optrarray + i)) = l;
}

// FUNCTION: BFME2 0x006B3BD0 size=89 name=?str_is_less@@YAHPAKPAEKKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static int str_is_less(unsigned long *optrarray, unsigned char *strarray, unsigned long numstrings, unsigned long a, unsigned long b)
{
	int slen;

	slen = (int)*(strarray + *(optrarray + a));
	if (slen > (int)*(strarray + *(optrarray + b)))
		slen = (int)*(strarray + *(optrarray + b));

	slen = strncmp(strarray + *(optrarray + a), strarray + *(optrarray + b), slen);

	if (slen == 0)
	{
		if (*(strarray + *(optrarray + a)) > *(strarray + *(optrarray + b)))
			return 1;
		return 0;
	}

	if (slen < 0)
		return 1;

	return 0;
}

// FUNCTION: BFME2 0x006B3C30 size=343 name=?strsift@@YAXPAKPAEKKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void strsift(unsigned long *optrarray, unsigned char *strarray, unsigned long numstrings, unsigned long i, unsigned long j)
{
	unsigned long k;
	unsigned char temp[80];
	unsigned char tlen;

	while ((i + i) <= j)
	{
		k = i + i;
		if (k < j)
			if (str_is_less(optrarray, strarray, numstrings, k, k + 1))
				++k;
		if (str_is_less(optrarray, strarray, numstrings, i, k))
		{
			tlen = *(strarray + *(optrarray + k));
			MoveMemory(&temp[0], strarray + *(optrarray + k), (unsigned long)(tlen + 1));

			tlen = *(strarray + *(optrarray + i));
			stradjust(optrarray, strarray, numstrings, k, tlen);
			MoveMemory(strarray + *(optrarray + k), strarray + *(optrarray + i), (unsigned long)(tlen + 1));

			tlen = temp[0];
			stradjust(optrarray, strarray, numstrings, i, tlen);
			MoveMemory(strarray + *(optrarray + i), &temp[0], (unsigned long)(tlen + 1));
			i = k;
		}
		else
			i = j + 1;
	}
}

// FUNCTION: BFME2 0x006B3D90 size=59 name=?ToggleBitRun@@YAXPAKKKI@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void ToggleBitRun(unsigned long *bitmap, unsigned long bit_addr, unsigned long nbits, unsigned int val)
{
	unsigned long bindex;
	unsigned long bitnumb;

	while (nbits--)
	{
		bindex = bit_addr >> 5;
		bitnumb = bit_addr % 32;
		if (val)
			bitmap[bindex] |= (1L << bitnumb);
		else
			bitmap[bindex] &= ~(1L << bitnumb);
		bit_addr++;
	}
}

// FUNCTION: BFME2 0x006B3DD0 size=40 name=?FlipBitRun@@YAXPAKKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void FlipBitRun(unsigned long *bitmap, unsigned long bit_addr, unsigned long nbits)
{
	unsigned long bindex;
	unsigned long bitnumb;

	while (nbits--)
	{
		bindex = bit_addr >> 5;
		bitnumb = bit_addr % 32;
		bitmap[bindex] ^= (1L << bitnumb);
		bit_addr++;
	}
}

// FUNCTION: BFME2 0x006B3E00 size=533 name=?DoEmFloat@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void DoEmFloat(void)
{
	EmFloatStruct *locemfloatstruct;
	InternalFPF *abase;
	InternalFPF *bbase;
	InternalFPF *cbase;
	unsigned long accumtime;
	double iterations;
	unsigned long tickcount;
	char *errorcontext;
	int systemerror;
	unsigned long loops;

	locemfloatstruct = &global_emfloatstruct;
	errorcontext = "";

	abase = AllocateMemory(locemfloatstruct->arraysize * sizeof(InternalFPF), &systemerror);
	if (systemerror)
	{
		ReportError(errorcontext, systemerror);
		ErrorExit();
	}

	bbase = AllocateMemory(locemfloatstruct->arraysize * sizeof(InternalFPF), &systemerror);
	if (systemerror)
	{
		ReportError(errorcontext, systemerror);
		FreeMemory(abase, &systemerror);
		ErrorExit();
	}

	cbase = AllocateMemory(locemfloatstruct->arraysize * sizeof(InternalFPF), &systemerror);
	if (systemerror)
	{
		ReportError(errorcontext, systemerror);
		FreeMemory(abase, &systemerror);
		FreeMemory(bbase, &systemerror);
		ErrorExit();
	}

	SetupCPUEmFloatArrays(abase, bbase, cbase, locemfloatstruct->arraysize);

	if (locemfloatstruct->adjust == 0)
	{
		locemfloatstruct->loops = 0;
		for (loops = 1; loops < 500000; loops += loops)
		{
			tickcount = DoEmFloatIteration(abase, bbase, cbase, locemfloatstruct->arraysize, loops);
			if (tickcount > global_min_ticks)
			{
				locemfloatstruct->loops = loops;
				break;
			}
		}
	}

	if (locemfloatstruct->loops == 0)
	{
		FreeMemory(abase, &systemerror);
		FreeMemory(bbase, &systemerror);
		FreeMemory(cbase, &systemerror);
		ErrorExit();
	}

	accumtime = 0;
	iterations = 0.0;
	do
	{
		accumtime += DoEmFloatIteration(abase, bbase, cbase, locemfloatstruct->arraysize, locemfloatstruct->loops);
		iterations += 1.0;
	} while (TicksToSecs(accumtime) < locemfloatstruct->request_secs);

	FreeMemory(abase, &systemerror);
	FreeMemory(bbase, &systemerror);
	FreeMemory(cbase, &systemerror);

	locemfloatstruct->emflops = (iterations * (double)locemfloatstruct->loops) / bfmeScale(accumtime);
	if (locemfloatstruct->adjust == 0)
		locemfloatstruct->adjust = 1;
}

// FUNCTION: BFME2 0x006B4020 size=102 name=?thefunction@@YANNNH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static double thefunction(double x, double omegan, int select)
{
	double growth;

	switch (select)
	{
	case 0:
		growth = pow(x + 1.0, x);
		return growth;
	case 1:
		return pow(x + 1.0, x) * cos(omegan * x);
	case 2:
		return pow(x + 1.0, x) * sin(omegan * x);
	}
	return 0.0;
}

// FUNCTION: BFME2 0x006B4090 size=65 name=?fillRandom008747F0@@YAXPAH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void fillRandom008747F0(int *arraybase)
{
	unsigned short i;
	unsigned short j;

	randnum(13);
	for (i = 0; i < ASSIGNROWS; i++)
		for (j = 0; j < ASSIGNROWS; j++)
			*arraybase++ = abs_randwc(5000000);
}

// FUNCTION: BFME2 0x006B40E0 size=38 name=?CopyToAssign@@YAXQAY0GF@J0@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void CopyToAssign(long arrayfrom[ASSIGNROWS][ASSIGNCOLS], long arrayto[ASSIGNROWS][ASSIGNCOLS])
{
	unsigned short i;
	unsigned short j;

	for (i = 0; i < ASSIGNROWS; i++)
		for (j = 0; j < ASSIGNCOLS; j++)
			arrayto[i][j] = arrayfrom[i][j];
}

// FUNCTION: BFME2 0x006B4110 size=149 name=?reduceMatrix@@YAXPAY0GF@H@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void reduceMatrix(int (*costMatrix)[101])
{
	int row;
	int column;
	for (row = 0; row < 101; ++row) {
		int lowest = 0x7fffffff;
		for (column = 0; column < 101; ++column) {
			if (costMatrix[row][column] < lowest)
				lowest = costMatrix[row][column];
		}
		for (column = 0; column < 101; ++column)
			costMatrix[row][column] -= lowest;
	}
	for (column = 0; column < 101; ++column) {
		int lowest = 0x7fffffff;
		for (row = 0; row < 101; ++row) {
			if (costMatrix[row][column] < lowest)
				lowest = costMatrix[row][column];
		}
		if (lowest) {
			for (row = 0; row < 101; ++row)
				costMatrix[row][column] -= lowest;
		}
	}
}

// FUNCTION: BFME2 0x006B41B0 size=711 name=?first_assignments@@YAHQAY0GF@JQAY0GF@F@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static int first_assignments(long tableau[][ASSIGNCOLS], short assignedtableau[][ASSIGNCOLS])
{
	unsigned short i;
	unsigned short j;
	unsigned short k;
	unsigned short numassigns;
	unsigned short totnumassigns;
	unsigned short numzeros;
	int selected = 0;

	for (i = 0; i < ASSIGNROWS; i++)
		for (j = 0; j < ASSIGNCOLS; j++)
			assignedtableau[i][j] = 0;

	totnumassigns = 0;
	do
	{
		numassigns = 0;
		for (i = 0; i < ASSIGNROWS; i++)
		{
			numzeros = 0;
			for (j = 0; j < ASSIGNCOLS; j++)
				if (tableau[i][j] == 0)
					if (assignedtableau[i][j] == 0)
					{
						numzeros++;
						selected = j;
					}
			if (numzeros == 1)
			{
				numassigns++;
				totnumassigns++;
				assignedtableau[i][selected] = 1;
				for (k = 0; k < ASSIGNROWS; k++)
					if ((k != i) && (tableau[k][selected] == 0))
						assignedtableau[k][selected] = 2;
			}
		}
		for (j = 0; j < ASSIGNCOLS; j++)
		{
			numzeros = 0;
			for (i = 0; i < ASSIGNROWS; i++)
				if (tableau[i][j] == 0)
					if (assignedtableau[i][j] == 0)
					{
						numzeros++;
						selected = i;
					}
			if (numzeros == 1)
			{
				numassigns++;
				totnumassigns++;
				assignedtableau[selected][j] = 1;
				for (k = 0; k < ASSIGNCOLS; k++)
					if ((k != j) && (tableau[selected][k] == 0))
						assignedtableau[selected][k] = 2;
			}
		}
	} while (numassigns != 0);

	if (totnumassigns == ASSIGNROWS)
		return totnumassigns;

	for (i = 0; i < ASSIGNROWS; i++)
	{
		selected = -1;
		for (j = 0; j < ASSIGNCOLS; j++)
			if ((tableau[i][j] == 0) && (assignedtableau[i][j] == 0))
			{
				selected = j;
				break;
			}
		if (selected != -1)
		{
			assignedtableau[i][selected] = 1;
			totnumassigns++;
			for (k = 0; k < ASSIGNCOLS; k++)
				if ((k != selected) && (tableau[i][k] == 0))
					assignedtableau[i][k] = 2;
			for (k = 0; k < ASSIGNROWS; k++)
				if ((k != i) && (tableau[k][selected] == 0))
					assignedtableau[k][selected] = 2;
		}
	}

	return totnumassigns;
}

// FUNCTION: BFME2 0x006B4480 size=485 name=?second_assignments@@YAXQAY0GF@JQAY0GF@F@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void second_assignments(long tableau[][ASSIGNCOLS], short assignedtableau[][ASSIGNCOLS])
{
	int i;
	int j;
	short linesrow[ASSIGNROWS];
	short linescol[ASSIGNCOLS];
	long smallest;
	unsigned short numassigns;
	unsigned short newrows;

	for (i = 0; i < ASSIGNROWS; i++)
		linesrow[i] = 0;
	for (i = 0; i < ASSIGNCOLS; i++)
		linescol[i] = 0;

	for (i = 0; i < ASSIGNROWS; i++)
	{
		numassigns = 0;
		for (j = 0; j < ASSIGNCOLS; j++)
			if (assignedtableau[i][j] == 1)
			{
				numassigns++;
				break;
			}
		if (numassigns == 0)
			linesrow[i] = 1;
	}

	do
	{
		newrows = 0;
		for (i = 0; i < ASSIGNROWS; i++)
		{
			if (linesrow[i] == 1)
				for (j = 0; j < ASSIGNCOLS; j++)
					if (tableau[i][j] == 0)
						linescol[j] = 1;
		}
		for (j = 0; j < ASSIGNCOLS; j++)
			if (linescol[j] == 1)
				for (i = 0; i < ASSIGNROWS; i++)
					if ((assignedtableau[i][j] == 1) && (linesrow[i] != 1))
					{
						linesrow[i] = 1;
						newrows++;
					}
	} while (newrows != 0);

	smallest = 0x7fffffff;
	for (i = 0; i < ASSIGNROWS; i++)
		if (linesrow[i] != 0)
			for (j = 0; j < ASSIGNCOLS; j++)
				if (linescol[j] != 1)
					if (tableau[i][j] < smallest)
						smallest = tableau[i][j];

	for (i = 0; i < ASSIGNROWS; i++)
		if (linesrow[i] != 0)
			for (j = 0; j < ASSIGNCOLS; j++)
				if (linescol[j] != 1)
					tableau[i][j] -= smallest;

	for (i = 0; i < ASSIGNROWS; i++)
		if (linesrow[i] == 0)
			for (j = 0; j < ASSIGNCOLS; j++)
				if (linescol[j] == 1)
					tableau[i][j] += smallest;
}

// FUNCTION: BFME2 0x006B4670 size=52 name=?mul@@YAGGG@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static unsigned short mul(unsigned short a, unsigned short b)
{
	unsigned long p;

	if (a)
	{
		if (b)
		{
			p = (unsigned long)(a * b);
			b = (unsigned short)(p & 0xFFFF);
			a = (unsigned short)(p >> 16);
			return b - a + (b < a);
		}
		else
			return 1 - a;
	}
	else
		return 1 - b;
}

// FUNCTION: BFME2 0x006B46B0 size=104 name=?inv@@YAGG@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static unsigned short inv(unsigned short x)
{
	unsigned short t0;
	unsigned short t1;
	unsigned short q;
	unsigned short y;

	if (x <= 1)
		return x;
	t1 = 0x10001 / x;
	y = 0x10001 % x;
	if (y == 1)
		return (1 - t1) & 0xFFFF;
	t0 = 1;
	do
	{
		q = x / y;
		x = x % y;
		t0 += q * t1;
		if (x == 1)
			return t0;
		q = y / x;
		y = y % x;
		t1 += q * t0;
	} while (y != 1);
	return (1 - t1) & 0xFFFF;
}

// FUNCTION: BFME2 0x006B4720 size=124 name=?en_key_idea@@YAXQAG0@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void en_key_idea(unsigned short userkey[], unsigned short Z[])
{
	int i;
	int j;

	for (j = 0; j < 8; j++)
		Z[j] = *userkey++;
	for (i = 0; j < KEYLEN; j++)
	{
		i++;
		Z[i + 7] = (Z[i & 7] << 9) | (Z[(i + 1) & 7] >> 7);
		Z += i & 8;
		i &= 7;
	}
}

// FUNCTION: BFME2 0x006B47A0 size=358 name=?de_key_idea@@YAXQAG0@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void de_key_idea(IDEAkey Z, IDEAkey DK)
{
	IDEAkey TT;
	int j;
	unsigned short t1;
	unsigned short t2;
	unsigned short t3;
	unsigned short *p;

	p = TT + KEYLEN;

	t1 = inv(*Z++);
	t2 = -*Z++;
	t3 = -*Z++;
	*--p = inv(*Z++);
	*--p = t3;
	*--p = t2;
	*--p = t1;

	for (j = 1; j < ROUNDS; j++)
	{
		t1 = *Z++;
		*--p = *Z++;
		*--p = t1;
		t1 = inv(*Z++);
		t2 = -*Z++;
		t3 = -*Z++;
		*--p = inv(*Z++);
		*--p = t2;
		*--p = t3;
		*--p = t1;
	}
	t1 = *Z++;
	*--p = *Z++;
	*--p = t1;
	t1 = inv(*Z++);
	t2 = -*Z++;
	t3 = -*Z++;
	*--p = inv(*Z++);
	*--p = t3;
	*--p = t2;
	*--p = t1;

	for (j = 0, p = TT; j < KEYLEN; j++)
	{
		*DK++ = *p;
		*p++ = 0;
	}
}

// FUNCTION: BFME2 0x006B4910 size=558 name=?cipher_idea@@YAXQAG00@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void cipher_idea(unsigned short in[4], unsigned short out[4], IDEAkey Z)
{
	unsigned short x1;
	unsigned short x2;
	unsigned short x3;
	unsigned short x4;
	unsigned short t1;
	unsigned short t2;
	int r = ROUNDS;

	x1 = *in++;
	x2 = *in++;
	x3 = *in++;
	x4 = *in;

	do
	{
		x1 = mul(x1 & 0xFFFF, *Z++);
		x2 += *Z++;
		x3 += *Z++;
		x4 = mul(x4 & 0xFFFF, *Z++);

		t2 = x1 ^ x3;
		t2 = mul(t2 & 0xFFFF, *Z++);
		t1 = t2 + (x2 ^ x4);
		t1 = mul(t1 & 0xFFFF, *Z++);
		t2 = t1 + t2;

		x1 ^= t1;
		x4 ^= t2;

		t2 ^= x2;
		x2 = x3 ^ t1;
		x3 = t2;
	} while (--r);
	x1 = mul(x1 & 0xFFFF, *Z++);
	*out++ = x1;
	*out++ = x3 + *Z++;
	*out++ = x2 + *Z++;
	x4 = mul(x4 & 0xFFFF, *Z);
	*out = x4;
}

// FUNCTION: BFME2 0x006B4B40 size=158 name=?create_text_line@@YAXPADJ@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void create_text_line(char *dt, long nchars)
{
	unsigned long charssofar;
	unsigned long tomove;
	char myword[40];
	char *wordptr;

	charssofar = 0;
	do
	{
		wordptr = wordcatarray[abs_randwc(50)];
		MoveMemory(myword, wordptr, strlen(wordptr) + 1);

		tomove = strlen(myword) + 1;
		myword[tomove - 1] = ' ';

		if ((tomove + charssofar) > nchars)
			tomove = nchars - charssofar;

		MoveMemory(dt, myword, tomove);
		charssofar += tomove;
		dt += tomove;
	} while (charssofar < nchars);
}

// FUNCTION: BFME2 0x006B4BE0 size=84 name=?create_text_block@@YAXPADKG@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void create_text_block(char *tb, unsigned long tblen, unsigned short maxlinlen)
{
	unsigned long bytessofar;
	unsigned long linelen;

	bytessofar = 0;
	do
	{
		linelen = abs_randwc(maxlinlen - 6) + 6;
		if ((linelen + bytessofar) > tblen)
			linelen = tblen - bytessofar;

		if (linelen > 1)
			create_text_line(tb, linelen);
		tb += linelen - 1;
		*tb++ = '\n';

		bytessofar += linelen;
	} while (bytessofar < tblen);
}

// FUNCTION: BFME2 0x006B4C40 size=50 name=?SetCompBit@@YAXPAEKD@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void SetCompBit(unsigned char *comparray, unsigned long bitoffset, char bitchar)
{
	unsigned long byteoffset;
	int bitnumb;

	byteoffset = bitoffset >> 3;
	bitnumb = bitoffset % 8;

	if (bitchar == '1')
		comparray[byteoffset] |= (1 << bitnumb);
	else
		comparray[byteoffset] &= ~(1 << bitnumb);
}

// FUNCTION: BFME2 0x006B4C80 size=26 name=?GetCompBit@@YAHPAEK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static int GetCompBit(unsigned char *comparray, unsigned long bitoffset)
{
	unsigned long byteoffset;
	int bitnumb;

	byteoffset = bitoffset >> 3;
	bitnumb = bitoffset % 8;

	return (1 << bitnumb) & comparray[byteoffset];
}

// FUNCTION: BFME2 0x006B4CA0 size=169 name=?do_mid_forward@@YAXH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void do_mid_forward(int patt)
{
	double sum;
	int neurode;
	int i;

	for (neurode = 0; neurode < MID_SIZE; neurode++)
	{
		sum = 0.0;
		for (i = 0; i < IN_SIZE; i++)
			sum += mid_wts[neurode][i] * in_pats[patt][i];
		sum = 1.0 / (1.0 + exp(-sum));
		mid_out[neurode] = sum;
	}
}

// FUNCTION: BFME2 0x006B4D50 size=159 name=?do_out_forward@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void do_out_forward(void)
{
	double sum;
	int neurode;
	int i;

	for (neurode = 0; neurode < OUT_SIZE; neurode++)
	{
		sum = 0.0;
		for (i = 0; i < MID_SIZE; i++)
			sum += out_wts[neurode][i] * mid_out[i];
		sum = 1.0 / (1.0 + exp(-sum));
		out_out[neurode] = sum;
	}
}

// FUNCTION: BFME2 0x006B4DF0 size=10 name=?do_forward_pass@@YAXH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void do_forward_pass(int patt)
{
	do_mid_forward(patt);
	do_out_forward();
}

// FUNCTION: BFME2 0x006B4E00 size=744 name=?do_out_error@@YAXH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void do_out_error(int patt)
{
	int neurode;
	double error;
	double tot_error;
	double sum;

	tot_error = 0.0;
	sum = 0.0;
	for (neurode = 0; neurode < OUT_SIZE; neurode++)
	{
		out_error[neurode] = out_pats[patt][neurode] - out_out[neurode];
		error = out_error[neurode];
		if (error < 0.0)
		{
			sum += -error;
			if (-error > tot_error)
				tot_error = -error;
		}
		else
		{
			sum += error;
			if (error > tot_error)
				tot_error = error;
		}
	}
	avg_out_error[patt] = sum / OUT_SIZE;
	tot_out_error[patt] = tot_error;
}

// FUNCTION: BFME2 0x006B50F0 size=294 name=?worst_pass_error@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void worst_pass_error(void)
{
	double error;
	double sum;
	int i;

	error = 0.0;
	sum = 0.0;
	for (i = 0; i < numpats; i++)
	{
		if (tot_out_error[i] > error)
			error = tot_out_error[i];
		sum += avg_out_error[i];
	}
	worst_error = error;
	average_error = sum / numpats;
}

// FUNCTION: BFME2 0x006B5220 size=153 name=?do_mid_error@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void do_mid_error(void)
{
	double sum;
	int neurode;
	int i;

	for (neurode = 0; neurode < MID_SIZE; neurode++)
	{
		sum = 0.0;
		for (i = 0; i < OUT_SIZE; i++)
			sum += out_wts[i][neurode] * out_error[i];
		mid_error[neurode] = mid_out[neurode] * (1 - mid_out[neurode]) * sum;
	}
}

// FUNCTION: BFME2 0x006B52C0 size=468 name=?adjust_out_wts@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void adjust_out_wts(void)
{
	int weight;
	int neurode;
	double learn;
	double delta;
	double alph;

	learn = 0.09;
	alph = 0.09;
	for (neurode = 0; neurode < OUT_SIZE; neurode++)
	{
		for (weight = 0; weight < MID_SIZE; weight++)
		{
			delta = learn * out_error[neurode] * mid_out[weight];
			delta += alph * out_wt_change[neurode][weight];
			out_wts[neurode][weight] += delta;
			out_wt_cum_change[neurode][weight] += delta;
		}
	}
}

// FUNCTION: BFME2 0x006B54A0 size=421 name=?adjust_mid_wts@@YAXH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void adjust_mid_wts(int patt)
{
	int weight;
	int neurode;
	double learn;
	double alph;
	double delta;

	learn = 0.09;
	alph = 0.09;
	for (neurode = 0; neurode < MID_SIZE; neurode++)
	{
		for (weight = 0; weight < IN_SIZE; weight++)
		{
			delta = learn * mid_error[neurode] * in_pats[patt][weight];
			delta += alph * mid_wt_change[neurode][weight];
			mid_wts[neurode][weight] += delta;
			mid_wt_cum_change[neurode][weight] += delta;
		}
	}
}

// FUNCTION: BFME2 0x006B5650 size=24 name=?do_back_pass@@YAXH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void do_back_pass(int patt)
{
	do_out_error(patt);
	do_mid_error();
	adjust_out_wts();
	adjust_mid_wts(patt);
}

// FUNCTION: BFME2 0x006B5670 size=107 name=?move_wt_changes@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void move_wt_changes(void)
{
	int i;
	int j;

	for (i = 0; i < MID_SIZE; i++)
		for (j = 0; j < IN_SIZE; j++)
		{
			mid_wt_change[i][j] = mid_wt_cum_change[i][j];
			mid_wt_cum_change[i][j] = 0.0;
		}

	for (i = 0; i < OUT_SIZE; i++)
		for (j = 0; j < MID_SIZE; j++)
		{
			out_wt_change[i][j] = out_wt_cum_change[i][j];
			out_wt_cum_change[i][j] = 0.0;
		}
}

// FUNCTION: BFME2 0x006B56E0 size=325 name=?check_out_error@@YAHXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static int check_out_error(void)
{
	int result;
	int i;
	int error;

	result = 1;
	error = 0;
	worst_pass_error();

	for (i = 0; i < numpats; i++)
	{
		if (worst_error >= 0.1)
			result = 0;
		if (tot_out_error[i] >= 16.0)
			error = 1;
	}

	if (error == 1)
		result = -1;

	return result;
}

// FUNCTION: BFME2 0x006B5830 size=53 name=?bfmeClearAll@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void bfmeClearAll(void)
{
	memset(mid_wt_change, 0, sizeof(mid_wt_change));
	memset(mid_wt_cum_change, 0, sizeof(mid_wt_cum_change));
	memset(out_wt_change, 0, sizeof(out_wt_change));
	memset(out_wt_cum_change, 0, sizeof(out_wt_cum_change));
}

// FUNCTION: BFME2 0x006B5870 size=171 name=?randomize_wts@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void randomize_wts(void)
{
	int neurode;
	int i;
	double value;

	for (neurode = 0; neurode < MID_SIZE; neurode++)
	{
		for (i = 0; i < IN_SIZE; i++)
		{
			value = (double)abs_randwc(100000);
			value = value / 100000.0 - 0.5;
			mid_wts[neurode][i] = value / 2;
		}
	}
	for (neurode = 0; neurode < OUT_SIZE; neurode++)
	{
		for (i = 0; i < MID_SIZE; i++)
		{
			value = (double)abs_randwc(100000);
			value = value / 10000.0 - 0.5;
			out_wts[neurode][i] = value / 2;
		}
	}
}

// FUNCTION: BFME2 0x006B5920 size=29 name=?bfme_skip_line@@YAPADPAD@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static char *bfme_skip_line(char *cursor)
{
	while (*cursor != '\n' && *cursor != '\0')
		cursor++;
	if (*cursor == '\n')
		cursor++;
	return cursor;
}

// FUNCTION: BFME2 0x006B5940 size=755 name=?read_data_file@@YAHXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static int read_data_file(void)
{
	int xinsize;
	int yinsize;
	int youtsize;
	int patt;
	int element;
	int i;
	int row;
	int vals_read;
	int val1;
	int val2;
	int val3;
	int val4;
	int val5;
	int val6;
	int val7;
	int val8;
	size_t part1len;
	size_t part2len;
	char *data;
	char *cursor;

	part1len = strlen(bfme_nnet_data_part1);
	part2len = strlen(bfme_nnet_data_part2);
	data = malloc(part1len + part2len + 1);
	memcpy(data, bfme_nnet_data_part1, part1len);
	memcpy(data + part1len, bfme_nnet_data_part2, part2len);
	data[part1len + part2len] = '\0';

	cursor = data;
	vals_read = sscanf(cursor, "%d  %d  %d", &xinsize, &yinsize, &youtsize);
	cursor = bfme_skip_line(cursor);
	if (vals_read != 3)
		return -1;

	vals_read = sscanf(cursor, "%d", &numpats);
	cursor = bfme_skip_line(cursor);
	if (vals_read != 1)
		return -1;
	if (numpats > MAXPATS)
		numpats = MAXPATS;

	for (patt = 0; patt < numpats; patt++)
	{
		element = 0;
		for (row = 0; row < yinsize; row++)
		{
			vals_read = sscanf(cursor, "%d  %d  %d  %d  %d", &val1, &val2, &val3, &val4, &val5);
			cursor = bfme_skip_line(cursor);
			if (vals_read != 5)
				return -1;
			element = row * xinsize;

			in_pats[patt][element] = (double)val1;
			element++;
			in_pats[patt][element] = (double)val2;
			element++;
			in_pats[patt][element] = (double)val3;
			element++;
			in_pats[patt][element] = (double)val4;
			element++;
			in_pats[patt][element] = (double)val5;
			element++;
		}
		for (i = 0; i < IN_SIZE; i++)
		{
			if (in_pats[patt][i] >= 0.9)
				in_pats[patt][i] = 0.9;
			if (in_pats[patt][i] <= 0.1)
				in_pats[patt][i] = 0.1;
		}
		element = 0;
		vals_read = sscanf(cursor, "%d  %d  %d  %d  %d  %d  %d  %d", &val1, &val2, &val3, &val4, &val5, &val6, &val7, &val8);
		cursor = bfme_skip_line(cursor);

		out_pats[patt][element] = (double)val1;
		element++;
		out_pats[patt][element] = (double)val2;
		element++;
		out_pats[patt][element] = (double)val3;
		element++;
		out_pats[patt][element] = (double)val4;
		element++;
		out_pats[patt][element] = (double)val5;
		element++;
		out_pats[patt][element] = (double)val6;
		element++;
		out_pats[patt][element] = (double)val7;
		element++;
		out_pats[patt][element] = (double)val8;
		element++;
	}

	free(data);
	return 0;
}

// FUNCTION: BFME2 0x006B5C40 size=82 name=?LUFreeMem@@YAXPAN000@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void LUFreeMem(double *a, double *b, double *abase, double *bbase)
{
	int systemerror;

	FreeMemory(a, &systemerror);
	FreeMemory(b, &systemerror);
	FreeMemory(LUtempvv, &systemerror);

	if (abase != 0)
		FreeMemory(abase, &systemerror);
	if (bbase != 0)
		FreeMemory(bbase, &systemerror);
}

// FUNCTION: BFME2 0x006B5CA0 size=409 name=?build_problem@@YAXQAY0GF@NHQAN@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void build_problem(double a[][LUARRAYCOLS], int n, double b[LUARRAYROWS])
{
	long i;
	long j;
	long k;
	long k1;
	double rcon;

	randnum(13);

	for (i = 0; i < n; i++)
	{
		b[i] = (double)(abs_randwc(100) + 1);
		for (j = 0; j < n; j++)
			if (i == j)
				a[i][j] = (double)(abs_randwc(1000) + 1);
			else
				a[i][j] = 0.0;
	}

	for (i = 0; i < 8 * n; i++)
	{
		k = abs_randwc(n);
		k1 = abs_randwc(n);
		if (k != k1)
		{
			if (k < k1)
				rcon = 1.0;
			else
				rcon = -1.0;
			for (j = 0; j < n; j++)
				a[k][j] += rcon * a[k1][j];
			b[k] += rcon * b[k1];
		}
	}
}

// FUNCTION: BFME2 0x006B5E40 size=1541 name=?ludcmp@@YAHQAY0GF@NHQAHPAH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static int ludcmp(double a[][LUARRAYCOLS], int n, int indx[], int *d)
{
	double big;
	double sum;
	double dum;
	int i;
	int j;
	int k;
	int imax = 0;
	double tiny;

	tiny = 1.0e-20;

	*d = 1;

	for (i = 0; i < n; i++)
	{
		big = 0.0;
		for (j = 0; j < n; j++)
			if ((double)fabs(a[i][j]) > big)
				big = fabs(a[i][j]);
		if (big == 0.0)
			return 0;
		LUtempvv[i] = 1.0 / big;
	}

	for (j = 0; j < n; j++)
	{
		if (j != 0)
			for (i = 0; i < j; i++)
			{
				sum = a[i][j];
				if (i != 0)
					for (k = 0; k < i; k++)
						sum -= (a[i][k] * a[k][j]);
				a[i][j] = sum;
			}
		big = 0.0;
		for (i = j; i < n; i++)
		{
			sum = a[i][j];
			if (j != 0)
				for (k = 0; k < j; k++)
					sum -= a[i][k] * a[k][j];
			a[i][j] = sum;
			dum = LUtempvv[i] * fabs(sum);
			if (dum >= big)
			{
				big = dum;
				imax = i;
			}
		}
		if (j != imax)
		{
			for (k = 0; k < n; k++)
			{
				dum = a[imax][k];
				a[imax][k] = a[j][k];
				a[j][k] = dum;
			}
			*d = -*d;
			dum = LUtempvv[imax];
			LUtempvv[imax] = LUtempvv[j];
			LUtempvv[j] = dum;
		}
		indx[j] = imax;
		if (a[j][j] == 0.0)
			a[j][j] = tiny;

		if (j != (n - 1))
		{
			dum = 1.0 / a[j][j];
			for (i = j + 1; i < n; i++)
				a[i][j] = a[i][j] * dum;
		}
	}

	return 1;
}

// FUNCTION: BFME2 0x006B6450 size=473 name=?lubksb@@YAXQAY0GF@NHQAHQAN@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void lubksb(double a[][LUARRAYCOLS], int n, int indx[LUARRAYROWS], double b[LUARRAYROWS])
{
	int i;
	int j;
	int ip;
	int ii;
	double sum;

	ii = -1;
	for (i = 0; i < n; i++)
	{
		ip = indx[i];
		sum = b[ip];
		b[ip] = b[i];
		if (ii != -1)
			for (j = ii; j < i; j++)
				sum -= a[i][j] * b[j];
		else if (sum != 0.0)
			ii = i;
		b[i] = sum;
	}

	for (i = (n - 1); i >= 0; i--)
	{
		sum = b[i];
		if (i != (n - 1))
			for (j = (i + 1); j < n; j++)
				sum -= a[i][j] * b[j];
		b[i] = sum / a[i][i];
	}
}

// FUNCTION: BFME2 0x006B6630 size=70 name=?lusolve@@YAHQAY0GF@NHQAN@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static int lusolve(double a[][LUARRAYCOLS], int n, double b[LUARRAYROWS])
{
	int indx[LUARRAYROWS];
	int d;

	if (ludcmp(a, n, indx, &d) == 0)
		return 0;

	lubksb(a, n, indx, b);
	return 1;
}

// FUNCTION: BFME2 0x006B6680 size=188 name=?NumHeapSort@@YAXPAJKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void NumHeapSort(long *array, unsigned long bottom, unsigned long top)
{
	unsigned long temp;
	unsigned long i;

	for (i = (top / 2); i > 0; --i)
		NumSift(array, i, top);

	for (i = top; i > 0; --i)
	{
		NumSift(array, bottom, i);
		temp = *array;
		*array = *(array + i);
		*(array + i) = temp;
	}
}

// FUNCTION: BFME2 0x006B6740 size=204 name=?StrHeapSort@@YAXPAKPAEKKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void StrHeapSort(unsigned long *optrarray, unsigned char *strarray, unsigned long numstrings, unsigned long bottom, unsigned long top)
{
	unsigned char temp[80];
	unsigned char tlen;
	unsigned long i;

	for (i = (top / 2); i > 0; --i)
		strsift(optrarray, strarray, numstrings, i, top);

	for (i = top; i > 0; --i)
	{
		strsift(optrarray, strarray, numstrings, 0, i);

		tlen = *strarray;
		MoveMemory(&temp[0], strarray, (unsigned long)(tlen + 1));

		tlen = *(strarray + *(optrarray + i));
		stradjust(optrarray, strarray, numstrings, 0, tlen);
		MoveMemory(strarray, strarray + *(optrarray + i), (unsigned long)(tlen + 1));

		tlen = temp[0];
		stradjust(optrarray, strarray, numstrings, i, tlen);
		MoveMemory(strarray + *(optrarray + i), &temp[0], (unsigned long)(tlen + 1));
	}
}

// FUNCTION: BFME2 0x006B6810 size=385 name=?DoBitfieldIteration@@YAKPAK0J0@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static unsigned long DoBitfieldIteration(unsigned long *bitarraybase, unsigned long *bitoparraybase, long bitoparraysize, unsigned long *nbitops)
{
	unsigned long i;
	unsigned long bitoffset;
	unsigned long elapsed;

	*nbitops = 0;

	randnum(13);
	for (i = 0; i < global_bitopstruct.bitfieldarraysize; i++)
		*(bitarraybase + i) = 0x55555555;
	randnum(13);

	for (i = 0; i < bitoparraysize; i++)
	{
		*(bitoparraybase + i + i) = bitoffset = abs_randwc(262140);
		*nbitops += *(bitoparraybase + i + i + 1) = abs_randwc(262140 - bitoffset);
	}

	elapsed = StartStopwatch();

	for (i = 0; i < bitoparraysize; i++)
	{
		switch (i % 3)
		{
		case 0:
			ToggleBitRun(bitarraybase, *(bitoparraybase + i + i), *(bitoparraybase + i + i + 1), 1);
			break;
		case 1:
			ToggleBitRun(bitarraybase, *(bitoparraybase + i + i), *(bitoparraybase + i + i + 1), 0);
			break;
		case 2:
			FlipBitRun(bitarraybase, *(bitoparraybase + i + i), *(bitoparraybase + i + i + 1));
			break;
		}
	}

	return StopStopwatch(elapsed);
}

// FUNCTION: BFME2 0x006B69A0 size=259 name=?TrapezoidIntegrate@@YANNNHNH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static double TrapezoidIntegrate(double x0, double x1, int nsteps, double omegan, int select)
{
	double x;
	double dx;
	double rvalue;

	x = x0;
	dx = (x1 - x0) / (double)nsteps;
	rvalue = thefunction(x0, omegan, select) / 2.0;

	if (nsteps != 1)
	{
		--nsteps;
		while (--nsteps)
		{
			x += dx;
			rvalue += thefunction(x, omegan, select);
		}
	}
	rvalue = (rvalue + thefunction(x1, omegan, select) / 2.0) * dx;
	return rvalue;
}

// FUNCTION: BFME2 0x006B6AB0 size=106 name=?LoadAssignArrayWithRand@@YAXPAJK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void LoadAssignArrayWithRand(long *arraybase, unsigned long numarrays)
{
	longptr abase;
	longptr abase1;
	unsigned long i;

	abase.ptrs.p = arraybase;
	abase1.ptrs.p = arraybase;

	fillRandom008747F0(arraybase);
	if (numarrays > 1)
		for (i = 1; i < numarrays; i++)
		{
			abase1.ptrs.p += i * ASSIGNROWS * ASSIGNCOLS;
			CopyToAssign(*(abase.ptrs.ap), *(abase1.ptrs.ap));
		}
}

// FUNCTION: BFME2 0x006B6B20 size=96 name=?Assignment@@YAXQAY0GF@J@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void Assignment(long arraybase[][ASSIGNCOLS])
{
	short assignedtableau[ASSIGNROWS][ASSIGNCOLS];

	reduceMatrix(arraybase);
	while (first_assignments(arraybase, assignedtableau) != ASSIGNROWS)
		second_assignments(arraybase, assignedtableau);
}

// FUNCTION: BFME2 0x006B6B80 size=151 name=?DoIDEAIteration@@YAKPAE00KKQAG1@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static unsigned long DoIDEAIteration(unsigned char *plain1, unsigned char *crypt1, unsigned char *plain2, unsigned long arraysize, unsigned long nloops, IDEAkey Z, IDEAkey DK)
{
	unsigned long i;
	unsigned long j;
	unsigned long elapsed;

	elapsed = StartStopwatch();
	for (i = 0; i < nloops; i++)
	{
		for (j = 0; j < arraysize; j += (sizeof(unsigned short) * 4))
			cipher_idea(plain1 + j, crypt1 + j, Z);
		for (j = 0; j < arraysize; j += (sizeof(unsigned short) * 4))
			cipher_idea(crypt1 + j, plain2 + j, DK);
	}
	return StopStopwatch(elapsed);
}

// FUNCTION: BFME2 0x006B6C20 size=1504 name=?DoHuffIteration@@YAKPAD00KKPAUhuff_node@@@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static unsigned long DoHuffIteration(char *plaintext, char *comparray, char *decomparray, unsigned long arraysize, unsigned long nloops, huff_node *hufftree)
{
	unsigned int i;
	unsigned long j;
	int root;
	float lowfreq1;
	float lowfreq2;
	int lowidx1;
	int lowidx2;
	long bitoffset;
	long textoffset;
	long maxbitoffset;
	long bitstringlen;
	int c;
	char bitstring[30];
	unsigned long elapsed;

	elapsed = StartStopwatch();

	while (nloops--)
	{
		for (i = 0; i < 256; i++)
		{
			hufftree[i].freq = 0.0f;
			hufftree[i].c = (unsigned char)i;
		}

		for (j = 0; j < arraysize; j++)
			hufftree[(int)plaintext[j]].freq += 1.0f;

		for (i = 0; i < 256; i++)
			if (hufftree[i].freq != 0.0f)
				hufftree[i].freq /= (float)arraysize;

		memset(&hufftree[256], 0, sizeof(huff_node) * 256);

		for (i = 0; i < 512; i++)
		{
			if (hufftree[i].freq == 0.0f)
				hufftree[i].parent = 32000;
			else
				hufftree[i].parent = hufftree[i].left = hufftree[i].right = -1;
		}

		root = 255;
		while (1)
		{
			lowfreq1 = 2.0f;
			lowfreq2 = 2.0f;
			lowidx1 = -1;
			lowidx2 = -1;

			for (i = 0; i <= root; i++)
				if (hufftree[i].parent < 0)
					if (hufftree[i].freq < lowfreq1)
					{
						lowfreq1 = hufftree[i].freq;
						lowidx1 = i;
					}

			if (lowidx1 == -1)
				break;

			for (i = 0; i <= root; i++)
				if ((hufftree[i].parent < 0) && (i != lowidx1))
					if (hufftree[i].freq < lowfreq2)
					{
						lowfreq2 = hufftree[i].freq;
						lowidx2 = i;
					}

			if (lowidx2 == -1)
				break;

			root++;
			hufftree[lowidx1].parent = root;
			hufftree[lowidx2].parent = root;
			hufftree[root].freq = lowfreq1 + lowfreq2;
			hufftree[root].left = lowidx1;
			hufftree[root].right = lowidx2;
			hufftree[root].parent = -2;
		}

		bitoffset = 0;
		for (i = 0; i < arraysize; i++)
		{
			c = (int)plaintext[i];
			bitstringlen = 0;
			while (hufftree[c].parent != -2)
			{
				if (hufftree[hufftree[c].parent].left == c)
					bitstring[bitstringlen] = '0';
				else
					bitstring[bitstringlen] = '1';
				c = hufftree[c].parent;
				bitstringlen++;
			}

			while (bitstringlen--)
			{
				SetCompBit(comparray, bitoffset, bitstring[bitstringlen]);
				bitoffset++;
			}
		}

		maxbitoffset = bitoffset;
		bitoffset = 0;
		textoffset = 0;
		do
		{
			i = root;
			while (hufftree[i].left != -1)
			{
				if (GetCompBit(comparray, bitoffset) == 0)
					i = hufftree[i].left;
				else
					i = hufftree[i].right;
				bitoffset++;
			}
			decomparray[textoffset] = hufftree[i].c;
			textoffset++;
		} while (bitoffset < maxbitoffset);
	}

	return StopStopwatch(elapsed);
}

// FUNCTION: BFME2 0x006B7200 size=241 name=?DoNNetIteration@@YAKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static unsigned long DoNNetIteration(unsigned long nloops)
{
	unsigned long elapsed;
	int patt;

	elapsed = StartStopwatch();
	while (nloops--)
	{
		randomize_wts();
		bfmeClearAll();
		iteration_count = 1;
		learned = 0;
		numpasses = 0;
		while (learned == 0)
		{
			for (patt = 0; patt < numpats; patt++)
			{
				worst_error = 0.0;
				move_wt_changes();
				do_forward_pass(patt);
				do_back_pass(patt);
				iteration_count++;
			}
			numpasses++;
			learned = check_out_error();
		}
	}
	return StopStopwatch(elapsed);
}

// FUNCTION: BFME2 0x006B7300 size=430 name=?DoLUIteration@@YAKPAN000K@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static unsigned long DoLUIteration(double *a, double *b, double *abase, double *bbase, unsigned long numarrays)
{
	double *locabase;
	double *locbbase;
	LUdblptr ptra;
	unsigned long elapsed;
	unsigned long j;
	unsigned long i;

	for (j = 0; j < numarrays; j++)
	{
		locabase = abase + j * LUARRAYROWS * LUARRAYCOLS;
		locbbase = bbase + j * LUARRAYROWS;
		for (i = 0; i < LUARRAYROWS * LUARRAYCOLS; i++)
			*(locabase + i) = *(a + i);
		for (i = 0; i < LUARRAYROWS; i++)
			*(locbbase + i) = *(b + i);
	}

	elapsed = StartStopwatch();
	for (i = 0; i < numarrays; i++)
	{
		locabase = abase + i * LUARRAYROWS * LUARRAYCOLS;
		locbbase = bbase + i * LUARRAYROWS;
		ptra.ptrs.p = locabase;
		lusolve(*ptra.ptrs.ap, LUARRAYROWS, locbbase);
	}

	return StopStopwatch(elapsed);
}

// FUNCTION: BFME2 0x006B74B0 size=87 name=?DoNumSortIteration@@YAKPAJKI@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static unsigned long DoNumSortIteration(long *arraybase, unsigned long arraysize, unsigned int numarrays)
{
	unsigned long elapsed;
	unsigned long i;

	LoadNumArrayWithRand(arraybase, arraysize, numarrays);
	elapsed = StartStopwatch();
	for (i = 0; i < numarrays; i++)
		NumHeapSort(arraybase + i * arraysize, 0, arraysize - 1);
	elapsed = StopStopwatch(elapsed);
	return elapsed;
}

// FUNCTION: BFME2 0x006B7510 size=141 name=?DoStringSortIteration@@YAKPAEIK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static unsigned long DoStringSortIteration(unsigned char *arraybase, unsigned int numarrays, unsigned long arraysize)
{
	unsigned long *optrarray;
	unsigned long elapsed;
	unsigned long nstrings;
	int syserror;
	unsigned int i;
	unsigned long *tempobase;
	unsigned char *tempsbase;

	optrarray = LoadStringArray(arraybase, numarrays, &nstrings, arraysize);
	tempobase = optrarray;
	tempsbase = arraybase;

	elapsed = StartStopwatch();
	for (i = 0; i < numarrays; i++)
	{
		StrHeapSort(tempobase, tempsbase, nstrings, 0, nstrings - 1);
		tempobase += nstrings;
		tempsbase += arraysize + 100;
	}
	elapsed = StopStopwatch(elapsed);

	FreeMemory(optrarray, &syserror);
	return elapsed;
}

// FUNCTION: BFME2 0x006B75A0 size=483 name=?DoBitops@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void DoBitops(void)
{
	BitOpStruct *locbitopstruct;
	unsigned long *bitarraybase;
	unsigned long *bitoparraybase;
	unsigned long nbitops;
	unsigned long accumtime;
	double iterations;
	char *errorcontext;
	int systemerror;
	int ticks;

	locbitopstruct = &global_bitopstruct;
	errorcontext = "";

	if (locbitopstruct->adjust == 0)
	{
		bitarraybase = AllocateMemory(locbitopstruct->bitfieldarraysize * sizeof(unsigned long), &systemerror);
		if (systemerror)
		{
			ReportError(errorcontext, systemerror);
			ErrorExit();
		}

		locbitopstruct->bitoparraysize = 30;

		while (1)
		{
			bitoparraybase = AllocateMemory(locbitopstruct->bitoparraysize * 2 * sizeof(unsigned long), &systemerror);
			if (systemerror)
			{
				ReportError(errorcontext, systemerror);
				FreeMemory(bitarraybase, &systemerror);
				ErrorExit();
			}
			ticks = DoBitfieldIteration(bitarraybase, bitoparraybase, locbitopstruct->bitoparraysize, &nbitops);
			if (ticks > global_min_ticks)
				break;
			FreeMemory(bitoparraybase, &systemerror);
			locbitopstruct->bitoparraysize += 100;
		}
	}
	else
	{
		bitarraybase = AllocateMemory(locbitopstruct->bitfieldarraysize * sizeof(unsigned long), &systemerror);
		if (systemerror)
		{
			ReportError(errorcontext, systemerror);
			ErrorExit();
		}
		bitoparraybase = AllocateMemory(locbitopstruct->bitoparraysize * 2 * sizeof(unsigned long), &systemerror);
		if (systemerror)
		{
			ReportError(errorcontext, systemerror);
			FreeMemory(bitarraybase, &systemerror);
			ErrorExit();
		}
	}

	accumtime = 0;
	iterations = 0.0;
	do
	{
		accumtime += DoBitfieldIteration(bitarraybase, bitoparraybase, locbitopstruct->bitoparraysize, &nbitops);
		iterations += (double)nbitops;
	} while (TicksToSecs(accumtime) < locbitopstruct->request_secs);

	FreeMemory(bitarraybase, &systemerror);
	FreeMemory(bitoparraybase, &systemerror);
	locbitopstruct->bitopspersec = iterations / bfmeScale(accumtime);
	if (locbitopstruct->adjust == 0)
		locbitopstruct->adjust = 1;
}

// FUNCTION: BFME2 0x006B7790 size=277 name=?DoFPUTransIteration@@YAKPAN0K@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static unsigned long DoFPUTransIteration(double *abase, double *bbase, unsigned long arraysize)
{
	double omega;
	unsigned long i;
	unsigned long elapsed;

	elapsed = StartStopwatch();

	*abase = TrapezoidIntegrate(0.0, 2.0, 200, 0.0, 0) / 2.0;

	omega = 3.1415926535897932;

	for (i = 1; i < arraysize; i++)
	{
		*(abase + i) = TrapezoidIntegrate(0.0, 2.0, 200, omega * (double)i, 1);
		*(bbase + i) = TrapezoidIntegrate(0.0, 2.0, 200, omega * (double)i, 2);
	}

	return StopStopwatch(elapsed);
}

// FUNCTION: BFME2 0x006B78B0 size=62 name=?DoAssignIteration@@YAKPAJK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static unsigned long DoAssignIteration(long *arraybase, unsigned long numarrays)
{
	longptr abase;
	unsigned long elapsed;
	unsigned long i;

	abase.ptrs.p = arraybase;
	LoadAssignArrayWithRand(arraybase, numarrays);
	elapsed = StartStopwatch();
	for (i = 0; i < numarrays; i++)
	{
		abase.ptrs.p += i * ASSIGNROWS * ASSIGNCOLS;
		Assignment(*abase.ptrs.ap);
	}
	return StopStopwatch(elapsed);
}

// FUNCTION: BFME2 0x006B78F0 size=614 name=?DoIDEA@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void DoIDEA(void)
{
	IDEAStruct *locideastruct;
	unsigned long i;
	IDEAkey Z;
	IDEAkey DK;
	unsigned short userkey[8];
	unsigned long accumtime;
	double iterations;
	char *errorcontext;
	int systemerror;
	unsigned char *plain1;
	unsigned char *crypt1;
	unsigned char *plain2;

	locideastruct = &global_ideastruct;
	errorcontext = "";

	randnum(3);
	for (i = 0; i < 8; i++)
		userkey[i] = (unsigned short)(abs_randwc(60000) & 0xFFFF);
	for (i = 0; i < KEYLEN; i++)
		Z[i] = 0;

	en_key_idea(userkey, Z);
	de_key_idea(Z, DK);

	plain1 = AllocateMemory(locideastruct->arraysize, &systemerror);
	if (systemerror)
	{
		ReportError(errorcontext, systemerror);
		ErrorExit();
	}

	crypt1 = AllocateMemory(locideastruct->arraysize, &systemerror);
	if (systemerror)
	{
		ReportError(errorcontext, systemerror);
		FreeMemory(plain1, &systemerror);
		ErrorExit();
	}

	plain2 = AllocateMemory(locideastruct->arraysize, &systemerror);
	if (systemerror)
	{
		ReportError(errorcontext, systemerror);
		FreeMemory(plain1, &systemerror);
		FreeMemory(crypt1, &systemerror);
		ErrorExit();
	}

	for (i = 0; i < locideastruct->arraysize; i++)
		plain1[i] = (unsigned char)(abs_randwc(255) & 0xFF);

	if (locideastruct->adjust == 0)
	{
		for (locideastruct->loops = 100; locideastruct->loops < 500000; locideastruct->loops += 10)
			if (DoIDEAIteration(plain1, crypt1, plain2, locideastruct->arraysize, locideastruct->loops, Z, DK) > global_min_ticks)
				break;
	}

	accumtime = 0;
	iterations = 0.0;
	do
	{
		accumtime += DoIDEAIteration(plain1, crypt1, plain2, locideastruct->arraysize, locideastruct->loops, Z, DK);
		iterations += (double)locideastruct->loops;
	} while (TicksToSecs(accumtime) < locideastruct->request_secs);

	FreeMemory(plain1, &systemerror);
	FreeMemory(crypt1, &systemerror);
	FreeMemory(plain2, &systemerror);
	locideastruct->iterspersec = iterations / bfmeScale(accumtime);
	if (locideastruct->adjust == 0)
		locideastruct->adjust = 1;
}

// FUNCTION: BFME2 0x006B7B60 size=612 name=?DoHuffman@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void DoHuffman(void)
{
	HuffStruct *lochuffstruct;
	char *errorcontext;
	int systemerror;
	unsigned long accumtime;
	double iterations;
	char *comparray;
	char *decomparray;
	char *plaintext;

	lochuffstruct = &global_huffstruct;
	errorcontext = "";

	plaintext = AllocateMemory(lochuffstruct->arraysize, &systemerror);
	if (systemerror)
	{
		ReportError(errorcontext, systemerror);
		ErrorExit();
	}
	comparray = AllocateMemory(lochuffstruct->arraysize, &systemerror);
	if (systemerror)
	{
		ReportError(errorcontext, systemerror);
		FreeMemory(plaintext, &systemerror);
		ErrorExit();
	}
	decomparray = AllocateMemory(lochuffstruct->arraysize, &systemerror);
	if (systemerror)
	{
		ReportError(errorcontext, systemerror);
		FreeMemory(plaintext, &systemerror);
		FreeMemory(comparray, &systemerror);
		ErrorExit();
	}

	hufftree = AllocateMemory(sizeof(huff_node) * 512, &systemerror);
	if (systemerror)
	{
		ReportError(errorcontext, systemerror);
		FreeMemory(plaintext, &systemerror);
		FreeMemory(comparray, &systemerror);
		FreeMemory(decomparray, &systemerror);
		ErrorExit();
	}

	randnum(13);
	create_text_block(plaintext, lochuffstruct->arraysize - 1, 500);
	plaintext[lochuffstruct->arraysize - 1] = '\0';
	plaintextlen = lochuffstruct->arraysize;

	if (lochuffstruct->adjust == 0)
	{
		for (lochuffstruct->loops = 100; lochuffstruct->loops < 500000; lochuffstruct->loops += 10)
			if (DoHuffIteration(plaintext, comparray, decomparray, lochuffstruct->arraysize, lochuffstruct->loops, hufftree) > global_min_ticks)
				break;
	}

	accumtime = 0;
	iterations = 0.0;
	do
	{
		accumtime += DoHuffIteration(plaintext, comparray, decomparray, lochuffstruct->arraysize, lochuffstruct->loops, hufftree);
		iterations += (double)lochuffstruct->loops;
	} while (TicksToSecs(accumtime) < lochuffstruct->request_secs);

	FreeMemory(plaintext, &systemerror);
	FreeMemory(comparray, &systemerror);
	FreeMemory(decomparray, &systemerror);
	FreeMemory(hufftree, &systemerror);
	lochuffstruct->iterspersec = iterations / bfmeScale(accumtime);
	if (lochuffstruct->adjust == 0)
		lochuffstruct->adjust = 1;
}

// FUNCTION: BFME2 0x006B7DD0 size=222 name=?DoNNET@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void DoNNET(void)
{
	NNetStruct *locnnetstruct;
	char *errorcontext;
	unsigned long accumtime;
	double iterations;

	locnnetstruct = &global_nnetstruct;
	errorcontext = "";

	randnum(3);
	if (read_data_file() != 0)
		ErrorExit();

	if (locnnetstruct->adjust == 0)
	{
		for (locnnetstruct->loops = 1; locnnetstruct->loops < 500000; locnnetstruct->loops++)
		{
			randnum(3);
			if (DoNNetIteration(locnnetstruct->loops) > global_min_ticks)
				break;
		}
	}

	accumtime = 0;
	iterations = 0.0;
	do
	{
		randnum(3);
		accumtime += DoNNetIteration(locnnetstruct->loops);
		iterations += (double)locnnetstruct->loops;
	} while (TicksToSecs(accumtime) < locnnetstruct->request_secs);

	locnnetstruct->iterspersec = iterations / bfmeScale(accumtime);
	if (locnnetstruct->adjust == 0)
		locnnetstruct->adjust = 1;
}

// FUNCTION: BFME2 0x006B7EB0 size=946 name=?DoLU@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void DoLU(void)
{
	LUStruct *loclustruct;
	char *errorcontext;
	int systemerror;
	double *a;
	double *b;
	double *abase;
	double *bbase;
	LUdblptr ptra;
	int n;
	int i;
	unsigned long accumtime;
	double iterations;

	loclustruct = &global_lustruct;
	errorcontext = "";

	a = AllocateMemory(sizeof(double) * LUARRAYCOLS * LUARRAYROWS, &systemerror);
	b = AllocateMemory(sizeof(double) * LUARRAYROWS, &systemerror);
	n = LUARRAYROWS;

	LUtempvv = AllocateMemory(sizeof(double) * LUARRAYROWS, &systemerror);

	ptra.ptrs.p = a;
	build_problem(*ptra.ptrs.ap, n, b);

	if (loclustruct->adjust == 0)
	{
		loclustruct->numarrays = 0;
		for (i = 1; i <= 10000; i++)
		{
			abase = AllocateMemory(sizeof(double) * LUARRAYCOLS * LUARRAYROWS * (i + 1), &systemerror);
			if (systemerror)
			{
				ReportError(errorcontext, systemerror);
				LUFreeMem(a, b, 0, 0);
				ErrorExit();
			}
			bbase = AllocateMemory(sizeof(double) * LUARRAYROWS * (i + 1), &systemerror);
			if (systemerror)
			{
				ReportError(errorcontext, systemerror);
				LUFreeMem(a, b, abase, 0);
				ErrorExit();
			}
			if (DoLUIteration(a, b, abase, bbase, i) > global_min_ticks)
			{
				loclustruct->numarrays = i;
				break;
			}
			FreeMemory(abase, &systemerror);
			FreeMemory(bbase, &systemerror);
		}
		if (loclustruct->numarrays == 0)
		{
			LUFreeMem(a, b, abase, bbase);
			ErrorExit();
		}
	}
	else
	{
		abase = AllocateMemory(sizeof(double) * LUARRAYCOLS * LUARRAYROWS * loclustruct->numarrays, &systemerror);
		if (systemerror)
		{
			ReportError(errorcontext, systemerror);
			LUFreeMem(a, b, 0, 0);
			ErrorExit();
		}
		bbase = AllocateMemory(sizeof(double) * LUARRAYROWS * loclustruct->numarrays, &systemerror);
		if (systemerror)
		{
			ReportError(errorcontext, systemerror);
			LUFreeMem(a, b, abase, 0);
			ErrorExit();
		}
	}

	accumtime = 0;
	iterations = 0.0;
	do
	{
		accumtime += DoLUIteration(a, b, abase, bbase, loclustruct->numarrays);
		iterations += (double)loclustruct->numarrays;
	} while (TicksToSecs(accumtime) < loclustruct->request_secs);

	loclustruct->iterspersec = iterations / bfmeScale(accumtime);
	if (loclustruct->adjust == 0)
		loclustruct->adjust = 1;

	LUFreeMem(a, b, abase, bbase);
}

// FUNCTION: BFME2 0x006B8270 size=404 name=?DoNumSort@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void DoNumSort(void)
{
	SortStruct *numsortstruct;
	long *arraybase;
	long accumtime;
	double iterations;
	char *errorcontext;
	int systemerror;

	numsortstruct = &global_numsortstruct;
	errorcontext = "";

	if (numsortstruct->adjust == 0)
	{
		numsortstruct->numarrays = 1;
		while (1)
		{
			arraybase = AllocateMemory(sizeof(long) * numsortstruct->numarrays * numsortstruct->arraysize, &systemerror);
			if (systemerror)
			{
				ReportError(errorcontext, systemerror);
				FreeMemory(arraybase, &systemerror);
				ErrorExit();
			}
			if (DoNumSortIteration(arraybase, numsortstruct->arraysize, numsortstruct->numarrays) > global_min_ticks)
				break;
			FreeMemory(arraybase, &systemerror);
			if (numsortstruct->numarrays++ > 10000)
				ErrorExit();
		}
	}
	else
	{
		arraybase = AllocateMemory(sizeof(long) * numsortstruct->numarrays * numsortstruct->arraysize, &systemerror);
		if (systemerror)
		{
			ReportError(errorcontext, systemerror);
			FreeMemory(arraybase, &systemerror);
			ErrorExit();
		}
	}

	accumtime = 0;
	iterations = 0.0;
	do
	{
		accumtime += DoNumSortIteration(arraybase, numsortstruct->arraysize, numsortstruct->numarrays);
		iterations += 1.0;
	} while (TicksToSecs(accumtime) < numsortstruct->request_secs);

	FreeMemory(arraybase, &systemerror);
	numsortstruct->sortspersec = iterations * (double)numsortstruct->numarrays / bfmeScale(accumtime);
	if (numsortstruct->adjust == 0)
		numsortstruct->adjust = 1;
}

// FUNCTION: BFME2 0x006B8410 size=361 name=?DoStringSort@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void DoStringSort(void)
{
	SortStruct *strsortstruct;
	unsigned char *arraybase;
	long accumtime;
	double iterations;
	char *errorcontext;
	int systemerror;

	strsortstruct = &global_strsortstruct;
	errorcontext = "";

	if (strsortstruct->adjust == 0)
	{
		strsortstruct->numarrays = 1;
		while (1)
		{
			arraybase = AllocateMemory((strsortstruct->arraysize + 100) * (long)strsortstruct->numarrays, &systemerror);
			if (systemerror)
			{
				ReportError(errorcontext, systemerror);
				ErrorExit();
			}
			if (DoStringSortIteration(arraybase, strsortstruct->numarrays, strsortstruct->arraysize) > global_min_ticks)
				break;
			FreeMemory(arraybase, &systemerror);
			strsortstruct->numarrays += 1;
		}
	}
	else
	{
		arraybase = AllocateMemory((strsortstruct->arraysize + 100) * (long)strsortstruct->numarrays, &systemerror);
		if (systemerror)
		{
			ReportError(errorcontext, systemerror);
			ErrorExit();
		}
	}

	accumtime = 0;
	iterations = 0.0;
	do
	{
		accumtime += DoStringSortIteration(arraybase, strsortstruct->numarrays, strsortstruct->arraysize);
		iterations += (double)strsortstruct->numarrays;
	} while (TicksToSecs(accumtime) < strsortstruct->request_secs);

	FreeMemory(arraybase, &systemerror);
	strsortstruct->sortspersec = iterations / bfmeScale(accumtime);
	if (strsortstruct->adjust == 0)
		strsortstruct->adjust = 1;
}

// FUNCTION: BFME2 0x006B8580 size=507 name=?DoFourier@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void DoFourier(void)
{
	FourierStruct *locfourierstruct;
	double *abase;
	double *bbase;
	unsigned long accumtime;
	double iterations;
	char *errorcontext;
	int systemerror;

	locfourierstruct = &global_fourierstruct;
	errorcontext = "";

	if (locfourierstruct->adjust == 0)
	{
		locfourierstruct->arraysize = 100;
		while (1)
		{
			abase = AllocateMemory(locfourierstruct->arraysize * sizeof(double), &systemerror);
			if (systemerror)
			{
				ReportError(errorcontext, systemerror);
				ErrorExit();
			}

			bbase = AllocateMemory(locfourierstruct->arraysize * sizeof(double), &systemerror);
			if (systemerror)
			{
				ReportError(errorcontext, systemerror);
				FreeMemory(abase, &systemerror);
				ErrorExit();
			}

			if (DoFPUTransIteration(abase, bbase, locfourierstruct->arraysize) > global_min_ticks)
				break;

			FreeMemory(abase, &systemerror);
			FreeMemory(bbase, &systemerror);
			locfourierstruct->arraysize += 50;
		}
	}
	else
	{
		abase = AllocateMemory(locfourierstruct->arraysize * sizeof(double), &systemerror);
		if (systemerror)
		{
			ReportError(errorcontext, systemerror);
			ErrorExit();
		}

		bbase = AllocateMemory(locfourierstruct->arraysize * sizeof(double), &systemerror);
		if (systemerror)
		{
			ReportError(errorcontext, systemerror);
			FreeMemory(abase, &systemerror);
			ErrorExit();
		}
	}

	accumtime = 0;
	iterations = 0.0;
	do
	{
		accumtime += DoFPUTransIteration(abase, bbase, locfourierstruct->arraysize);
		iterations += (double)locfourierstruct->arraysize * 2.0 - 1.0;
	} while (TicksToSecs(accumtime) < locfourierstruct->request_secs);

	FreeMemory(abase, &systemerror);
	FreeMemory(bbase, &systemerror);

	locfourierstruct->fflops = iterations / bfmeScale(accumtime);
	if (locfourierstruct->adjust == 0)
		locfourierstruct->adjust = 1;
}

// FUNCTION: BFME2 0x006B8780 size=463 name=?DoAssign@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void DoAssign(void)
{
	AssignStruct *locassignstruct;
	long *arraybase;
	char *errorcontext;
	int systemerror;
	unsigned long accumtime;
	double iterations;

	locassignstruct = &global_assignstruct;
	errorcontext = "";

	if (locassignstruct->adjust == 0)
	{
		locassignstruct->numarrays = 1;
		while (1)
		{
			arraybase = AllocateMemory(sizeof(long) * ASSIGNROWS * ASSIGNCOLS * locassignstruct->numarrays, &systemerror);
			if (systemerror)
			{
				ReportError(errorcontext, systemerror);
				FreeMemory(arraybase, &systemerror);
				ErrorExit();
			}
			if (DoAssignIteration(arraybase, locassignstruct->numarrays) > global_min_ticks)
				break;
			FreeMemory(arraybase, &systemerror);
			locassignstruct->numarrays++;
		}
	}
	else
	{
		arraybase = AllocateMemory(sizeof(long) * ASSIGNROWS * ASSIGNCOLS * locassignstruct->numarrays, &systemerror);
		if (systemerror)
		{
			ReportError(errorcontext, systemerror);
			FreeMemory(arraybase, &systemerror);
			ErrorExit();
		}
	}

	accumtime = 0;
	iterations = 0.0;
	do
	{
		accumtime += DoAssignIteration(arraybase, locassignstruct->numarrays);
		iterations += 1.0;
	} while (TicksToSecs(accumtime) < locassignstruct->request_secs);

	FreeMemory(arraybase, &systemerror);
	locassignstruct->iterspersec = iterations * (double)locassignstruct->numarrays / bfmeScale(accumtime);
	if (locassignstruct->adjust == 0)
		locassignstruct->adjust = 1;
}
