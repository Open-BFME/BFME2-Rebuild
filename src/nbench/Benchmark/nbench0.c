// cl: /O2 /G6 /GS
// cl-arch: x87
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O006B3200 name-evidence=L
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

extern unsigned long global_min_secs;
extern unsigned long NumericSort_request_secs;
extern unsigned long StringSort_request_secs;
extern unsigned long Bitfield_request_secs;
extern unsigned long FPEmulation_request_secs;
extern unsigned long Fourier_request_secs;
extern unsigned long Assignment_request_secs;
extern unsigned long Idea_request_secs;
extern unsigned long Huffman_request_secs;
extern unsigned long NeuralNet_request_secs;
extern unsigned long LU_request_secs;

// FUNCTION: BFME2 0x006B3200 size=56 name=?set_request_secs@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void set_request_secs(void)
{
    NumericSort_request_secs = global_min_secs;
    StringSort_request_secs = global_min_secs;
    Bitfield_request_secs = global_min_secs;
    FPEmulation_request_secs = global_min_secs;
    Fourier_request_secs = global_min_secs;
    Assignment_request_secs = global_min_secs;
    Idea_request_secs = global_min_secs;
    Huffman_request_secs = global_min_secs;
    NeuralNet_request_secs = global_min_secs;
    LU_request_secs = global_min_secs;
}

// FUNCTION: BFME2 0x006B3240 size=92 name=?getscore@@YANH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B32D0 size=8 name=?output_string@@YAXPAD@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B32E0 size=674 name=?calc_confidence@@YAHQANHPAN11@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B3590 size=172 name=?bench_with_confidence@@YAHHPAN0PAK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B3640 size=673 name=_RunBenchmark evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
