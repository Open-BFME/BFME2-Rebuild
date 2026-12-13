// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000ABBB3 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x000ABBB3 size=60 name=?rva000ABBB3@@YAXMMMH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000ABBEF size=54 name=?rva000ABBEF@@YAXPAM00H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000ABC25 size=30 name=?fill@_STL@@YAXPAE0ABE@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000ABC43 size=46 name=?Rva000ABC43ExpandColor@@YAXPAIG@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

#include <string.h>

namespace _STL {
void fill(unsigned char *first, unsigned char *last, const unsigned char &value)
{
    memset(first, value, last - first);
}
}
