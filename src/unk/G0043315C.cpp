// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0043315C name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/DynamicAudioEventInfo.h"

// FUNCTION: BFME2 0x0043315C size=10 name=?get@Rva0043315CMaskedDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00433166 size=12 name=?get@Rva00433166ShrAnd32Field@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int DynamicAudioEventInfo::isLoopFlagOverridden() const
{
    return m_overriddenFields.test(1u);
}

// FUNCTION: BFME2 0x00433172 size=13 name=?get@Rva00433172Shr3And32Field@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int DynamicAudioEventInfo::isVolumeOverridden() const
{
    return m_overriddenFields.test(3u);
}

// FUNCTION: BFME2 0x0043317F size=13 name=?get@Rva0043317FShrNAnd32Field@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int DynamicAudioEventInfo::isMinVolumeOverridden() const
{
    return m_overriddenFields.test(4u);
}

// FUNCTION: BFME2 0x0043318C size=13 name=?get@Rva0043318CShrNAnd32Field@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int DynamicAudioEventInfo::isMinRangeOverridden() const
{
    return m_overriddenFields.test(5u);
}

// FUNCTION: BFME2 0x00433199 size=13 name=?get@Rva00433199ShrNAnd32Field@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int DynamicAudioEventInfo::isMaxRangeOverridden() const
{
    return m_overriddenFields.test(6u);
}

// FUNCTION: BFME2 0x004331A6 size=13 name=?get@Rva004331A6ShrNAnd32Field@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int DynamicAudioEventInfo::isPriorityOverridden() const
{
    return m_overriddenFields.test(7u);
}

// FUNCTION: BFME2 0x004331B3 size=19 name=?selectStorage@Rva000B56F0Object@@QAEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
const AsciiString *DynamicAudioEventInfo::selectName() const
{
    return m_overriddenFields.testMask(0x1) ? &m_originalName : &m_audioName;
}
