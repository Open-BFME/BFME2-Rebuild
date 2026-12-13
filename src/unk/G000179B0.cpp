// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000179B0 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00017B80 size=4 name=?get@Rva00017B80LeaField@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00017B90 size=8 name=?_FILE_I_avail@_STL@@YAHPBU_iobuf@@@Z evidence=L:vendored=stlport-4.5.3 tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00017BA0 size=15 name=?_FILE_I_postincr@_STL@@YAAADPAU_iobuf@@@Z evidence=L:vendored=stlport-4.5.3 tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00017BD0 size=23 name=?__get_fdigit@_STL@@YA_NAADPBD@Z evidence=L:vendored=stlport-4.5.3 tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00017BF0 size=35 name=?__get_fdigit_or_sep@_STL@@YA_NAADDPBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00017C20 size=23 name=?__get_digit_from_table@_STL@@YAHI@Z evidence=L:vendored=stlport-4.5.3 tier=B hypothesis:mm1-gap-unit

#include <stdio.h>

namespace _STL
{

int _FILE_I_avail(const FILE *file)
{
	return file->_cnt;
}

}
