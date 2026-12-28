// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00355C39 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00355C39 size=39 name=?Rva00355C39Interpolate@@YAHHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int interpolatePercent(int start, int end, int percent)
{
    const float fraction = percent / 100.0f;
    return start + static_cast<int>((end - start) * fraction);
}

// FUNCTION: BFME2 0x00355C60 size=23 name=??0ProgressIndicator@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00355C77 size=23 name=??1ProgressIndicator@@UAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit

#include "GameClient/LoadScreen.h"

ProgressIndicator::ProgressIndicator()
{
    m_next = TheProgressIndicator;
    TheProgressIndicator = this;
}

ProgressIndicator::~ProgressIndicator()
{
    if (TheProgressIndicator == this)
        TheProgressIndicator = m_next;
}
