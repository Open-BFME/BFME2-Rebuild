// platformsdk
// cl: /O2 /G6 /GS
// cl-arch: x87
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O006B3200 name-evidence=L
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

#include <windows.h>
#include <math.h>

#include "nbench/nbench1.h"

#define MINIMUM_TICKS 60
#define MINIMUM_SECONDS 1
#define NUMARRAYSIZE 8111
#define STRINGARRAYSIZE 8111
#define BITFARRAYSIZE 32768
#define EMFARRAYSIZE 3000
#define IDEAARRAYSIZE 4000
#define HUFFARRAYSIZE 5000

/* Test identifiers, the index into funcpointer and lx_bindex. */
#define TF_NUMSORT 0
#define TF_SSORT 1
#define TF_BITOP 2
#define TF_FPEMU 3
#define TF_FFPU 4
#define TF_ASSIGN 5
#define TF_IDEA 6
#define TF_HUFF 7
#define TF_NNET 8
#define TF_LU 9
#define NUMTESTS 10

extern unsigned long global_min_seconds;
extern int global_allstats;
extern int global_custrun;
extern int global_align;
extern int write_to_file;
extern int mem_array_ents;
extern int tests_to_do[NUMTESTS];

/* The test routines and the baseline score of each test. */
extern void (*funcpointer[])(void);
extern double lx_bindex[];

// FUNCTION: BFME2 0x006B3200 size=56 name=?set_request_secs@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void set_request_secs(void)
{
	global_numsortstruct.request_secs = global_min_seconds;
	global_strsortstruct.request_secs = global_min_seconds;
	global_bitopstruct.request_secs = global_min_seconds;
	global_emfloatstruct.request_secs = global_min_seconds;
	global_fourierstruct.request_secs = global_min_seconds;
	global_assignstruct.request_secs = global_min_seconds;
	global_ideastruct.request_secs = global_min_seconds;
	global_huffstruct.request_secs = global_min_seconds;
	global_nnetstruct.request_secs = global_min_seconds;
	global_lustruct.request_secs = global_min_seconds;
}

// FUNCTION: BFME2 0x006B3240 size=92 name=?getscore@@YANH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static double getscore(int fid)
{
	switch (fid)
	{
		case TF_NUMSORT:
			return global_numsortstruct.sortspersec;
		case TF_SSORT:
			return global_strsortstruct.sortspersec;
		case TF_BITOP:
			return global_bitopstruct.bitopspersec;
		case TF_FPEMU:
			return global_emfloatstruct.emflops;
		case TF_FFPU:
			return global_fourierstruct.fflops;
		case TF_ASSIGN:
			return global_assignstruct.iterspersec;
		case TF_IDEA:
			return global_ideastruct.iterspersec;
		case TF_HUFF:
			return global_huffstruct.iterspersec;
		case TF_NNET:
			return global_nnetstruct.iterspersec;
		case TF_LU:
			return global_lustruct.iterspersec;
	}
	return 0.0;
}

// FUNCTION: BFME2 0x006B32D0 size=8 name=?output_string@@YAXPAD@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static void output_string(char *buffer)
{
	OutputDebugString(buffer);
}

// FUNCTION: BFME2 0x006B32E0 size=674 name=?calc_confidence@@YAHQANHPAN11@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static int calc_confidence(double scores[], int num_scores, double *c_half_interval, double *smean, double *sdev)
{
	/* Student-t distribution up to 29 degrees of freedom. The value at 0 is never used. */
	double student_t[30] = {
		0.0, 12.706, 4.303, 3.182, 2.776, 2.571,
		2.447, 2.365, 2.306, 2.262, 2.228,
		2.201, 2.179, 2.160, 2.145, 2.131,
		2.120, 2.110, 2.101, 2.093, 2.086,
		2.080, 2.074, 2.069, 2.064, 2.060,
		2.056, 2.052, 2.048, 2.045
	};
	int i;

	if ((num_scores < 2) || (num_scores > 30))
	{
		output_string("Internal error: calc_confidence called with an illegal number of scores\n");
		return -1;
	}

	/* Mean */
	*smean = 0.0;
	for (i = 0; i < num_scores; i++)
		*smean += scores[i];
	*smean /= (double)num_scores;

	/* Standard deviation */
	*sdev = 0.0;
	for (i = 0; i < num_scores; i++)
		*sdev += (scores[i] - (*smean)) * (scores[i] - (*smean));
	*sdev /= (double)(num_scores - 1);
	*sdev = sqrt(*sdev);

	/* Length of the confidence half interval */
	*c_half_interval = student_t[num_scores - 1] * (*sdev) / sqrt((double)num_scores);
	return 0;
}

// FUNCTION: BFME2 0x006B3590 size=172 name=?bench_with_confidence@@YAHHPAN0PAK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
static int bench_with_confidence(int fid, double *mean, double *stdev, unsigned long *numtries)
{
	double myscores[30];
	double c_half_interval;
	int i;

	/* Get the first five scores, then begin confidence testing. */
	for (i = 0; i < 5; i++)
	{
		(*funcpointer[fid])();
		myscores[i] = getscore(fid);
	}
	*numtries = 5;

	while (1)
	{
		if (0 != calc_confidence(myscores, *numtries, &c_half_interval, mean, stdev))
			return -1;

		/* Is the half interval at most 5% of the mean? */
		if (c_half_interval / (*mean) <= 0.05)
			break;

		/* Get a new score, up to 30. */
		if (*numtries == 30)
			return -1;
		(*funcpointer[fid])();
		myscores[*numtries] = getscore(fid);
		*numtries += 1;
	}
	return 0;
}

// FUNCTION: BFME2 0x006B3640 size=673 name=_RunBenchmark evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
int RunBenchmark(int argc, char *argv[], float *floatIndex, float *intIndex, float *memIndex)
{
	int i;
	unsigned long bnumrun;
	double bmean;
	double bstdev;
	double lx_memindex;
	double lx_intindex;
	double lx_fpindex;
	DWORD oldPriorityClass;
	int oldThreadPriority;

	oldPriorityClass = GetPriorityClass(GetCurrentProcess());
	oldThreadPriority = GetThreadPriority(GetCurrentThread());
	SetPriorityClass(GetCurrentProcess(), HIGH_PRIORITY_CLASS);
	SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_HIGHEST);

	/* Set global parameters to default. */
	global_min_ticks = MINIMUM_TICKS;
	global_min_seconds = MINIMUM_SECONDS;
	global_allstats = 0;
	global_custrun = 0;
	global_align = 8;
	write_to_file = 0;
	lx_memindex = 1.0;
	lx_intindex = 1.0;
	lx_fpindex = 1.0;
	mem_array_ents = 0;

	/* All tests are run. */
	for (i = 0; i < NUMTESTS; i++)
		tests_to_do[i] = 1;

	set_request_secs();

	global_numsortstruct.adjust = 0;
	global_numsortstruct.arraysize = NUMARRAYSIZE;

	global_strsortstruct.adjust = 0;
	global_strsortstruct.arraysize = STRINGARRAYSIZE;

	global_bitopstruct.adjust = 0;
	global_bitopstruct.bitfieldarraysize = BITFARRAYSIZE;

	global_emfloatstruct.adjust = 0;
	global_emfloatstruct.arraysize = EMFARRAYSIZE;

	global_fourierstruct.adjust = 0;

	global_assignstruct.adjust = 0;

	global_ideastruct.adjust = 0;
	global_ideastruct.arraysize = IDEAARRAYSIZE;

	global_huffstruct.adjust = 0;
	global_huffstruct.arraysize = HUFFARRAYSIZE;

	global_nnetstruct.adjust = 0;

	global_lustruct.adjust = 0;

	/* Execute the tests. */
	for (i = 0; i < NUMTESTS; i++)
	{
		if (tests_to_do[i])
		{
			if (bench_with_confidence(i, &bmean, &bstdev, &bnumrun))
			{
				output_string("\n** WARNING: The current test result is NOT 95 % statistically certain.\n");
				output_string("** WARNING: The variation among the individual results is too large.\n");
				output_string("                    :");
			}

			/* Gather the integer, memory and floating-point indexes. */
			if ((i == 4) || (i == 8) || (i == 9))
			{
				lx_fpindex = lx_fpindex * (bmean / lx_bindex[i]);
			}
			else if ((i == 0) || (i == 3) || (i == 6) || (i == 7))
			{
				lx_intindex = lx_intindex * (bmean / lx_bindex[i]);
			}
			else
			{
				lx_memindex = lx_memindex * (bmean / lx_bindex[i]);
			}
		}
	}

	if (global_custrun == 0)
	{
		*memIndex = (float)pow(lx_memindex, .3333333333);
		*intIndex = (float)pow(lx_intindex, .25);
		*floatIndex = (float)pow(lx_fpindex, .3333333333);
	}

	SetThreadPriority(GetCurrentThread(), oldThreadPriority);
	SetPriorityClass(GetCurrentProcess(), oldPriorityClass);
	return 1;
}
