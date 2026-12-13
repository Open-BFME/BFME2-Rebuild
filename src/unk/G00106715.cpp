// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00106715 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00106715 size=108 name=?checkRange@BfmeB996Range@@QAEDHPAIPAD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "Common/File.h"
#include "GameNetwork/BfmeB996Range.h"


char BfmeB996Range::checkRange(int *tag, unsigned int *length, char *error)
{
    int bytesRead = m_file->read(tag, 4);
    *error = 0;
    if (bytesRead != 4) {
        if (bytesRead != 0) {
            *error = 1;
        }
        return 0;
    }

    int lengthRead = m_file->read(length, 4);
    unsigned int remaining = m_end - m_file->position();
    if (lengthRead == 4 && *length >= 8 && *length - 8 <= remaining) {
        return 1;
    }

    *error = 1;
    return 0;
}
