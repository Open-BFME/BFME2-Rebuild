// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#ifndef BFME2_NBENCH_NBENCH1_H
#define BFME2_NBENCH_NBENCH1_H

/* Parameters and results of the numeric and string sort benchmarks. */
typedef struct SortStruct
{
	int adjust;
	unsigned long request_secs;
	double sortspersec;
	unsigned short numarrays;
	unsigned long arraysize;
} SortStruct;

/* Parameters and results of the bitfield benchmark. */
typedef struct BitOpStruct
{
	int adjust;
	unsigned long request_secs;
	double bitopspersec;
	unsigned long bitoparraysize;
	unsigned long bitfieldarraysize;
} BitOpStruct;

/* Parameters and results of the emulated floating-point benchmark. */
typedef struct EmFloatStruct
{
	int adjust;
	unsigned long request_secs;
	unsigned long arraysize;
	unsigned long loops;
	double emflops;
} EmFloatStruct;

/* Parameters and results of the Fourier series benchmark. */
typedef struct FourierStruct
{
	int adjust;
	unsigned long request_secs;
	unsigned long arraysize;
	double fflops;
} FourierStruct;

/* Parameters and results of the assignment benchmark. */
typedef struct AssignStruct
{
	int adjust;
	unsigned long request_secs;
	unsigned long numarrays;
	double iterspersec;
} AssignStruct;

/* Parameters and results of the IDEA cipher benchmark. */
typedef struct IDEAStruct
{
	int adjust;
	unsigned long request_secs;
	unsigned long arraysize;
	unsigned long loops;
	double iterspersec;
} IDEAStruct;

/* Parameters and results of the Huffman compression benchmark. */
typedef struct HuffStruct
{
	int adjust;
	unsigned long request_secs;
	unsigned long arraysize;
	unsigned long loops;
	double iterspersec;
} HuffStruct;

/* Parameters and results of the neural net benchmark. */
typedef struct NNetStruct
{
	int adjust;
	unsigned long request_secs;
	unsigned long loops;
	double iterspersec;
} NNetStruct;

/* Parameters and results of the LU decomposition benchmark. */
typedef struct LUStruct
{
	int adjust;
	unsigned long request_secs;
	unsigned long numarrays;
	double iterspersec;
} LUStruct;

/* Rows and columns of one assignment benchmark cost matrix. */
#define ASSIGNROWS 101L
#define ASSIGNCOLS 101L

/* Walks the assignment benchmark arrays either element by element or as whole matrices. */
typedef struct longptr
{
	union
	{
		long *p;
		long (*ap)[][ASSIGNCOLS];
	} ptrs;
} longptr;

/* Rows and columns of one LU decomposition benchmark matrix. */
#define LUARRAYROWS 101L
#define LUARRAYCOLS 101L

/* Walks the LU benchmark arrays either element by element or as whole matrices. */
typedef struct LUdblptr
{
	union
	{
		double *p;
		double (*ap)[][LUARRAYCOLS];
	} ptrs;
} LUdblptr;

/* IDEA cipher rounds and the length of one expanded key schedule. */
#define ROUNDS 8
#define KEYLEN (6 * ROUNDS + 4)

/* One expanded IDEA encryption or decryption key schedule. */
typedef unsigned short IDEAkey[KEYLEN];

/* One node of the Huffman benchmark's code tree. */
typedef struct huff_node
{
	unsigned char c;
	float freq;
	int parent;
	int left;
	int right;
} huff_node;

extern SortStruct global_numsortstruct;
extern SortStruct global_strsortstruct;
extern BitOpStruct global_bitopstruct;
extern EmFloatStruct global_emfloatstruct;
extern FourierStruct global_fourierstruct;
extern AssignStruct global_assignstruct;
extern IDEAStruct global_ideastruct;
extern HuffStruct global_huffstruct;
extern NNetStruct global_nnetstruct;
extern LUStruct global_lustruct;
extern unsigned long global_min_ticks;

/* Neural net benchmark dimensions. */
#define MAXPATS 10
#define IN_X_SIZE 5
#define IN_Y_SIZE 7
#define IN_SIZE 35
#define MID_SIZE 8
#define OUT_SIZE 8

/* Neural net benchmark training state. */
extern double mid_wts[MID_SIZE][IN_SIZE];
extern double out_wts[OUT_SIZE][MID_SIZE];
extern double mid_out[MID_SIZE];
extern double out_out[OUT_SIZE];
extern double mid_error[MID_SIZE];
extern double out_error[OUT_SIZE];
extern double mid_wt_change[MID_SIZE][IN_SIZE];
extern double out_wt_change[OUT_SIZE][MID_SIZE];
extern double in_pats[MAXPATS][IN_SIZE];
extern double out_pats[MAXPATS][OUT_SIZE];
extern double tot_out_error[MAXPATS];
extern double out_wt_cum_change[OUT_SIZE][MID_SIZE];
extern double mid_wt_cum_change[MID_SIZE][IN_SIZE];
extern double worst_error;
extern double average_error;
extern double avg_out_error[MAXPATS];
extern int iteration_count;
extern int numpats;
extern int numpasses;
extern int learned;

/* Scratch row scale vector used by the LU decomposition benchmark. */
extern double *LUtempvv;

/* Training patterns for the neural net benchmark, stored as two halves of one text file. */
extern char *bfme_nnet_data_part1;
extern char *bfme_nnet_data_part2;

/* Word catalog sampled to build the Huffman benchmark plaintext. */
extern char *wordcatarray[];
extern huff_node *hufftree;
extern long plaintextlen;

/* The driver. Zero Hour declares it in Benchmark/benchmark.h. */
#ifdef __cplusplus
extern "C" {
#endif

int RunBenchmark(int argc, char *argv[], float *floatIndex, float *intIndex, float *memIndex);

#ifdef __cplusplus
}
#endif

#endif
