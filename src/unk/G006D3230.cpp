// cl: /O2 /G6 /DNDEBUG /MD /D_CRTIMP=
// cl-arch: x87
#include "Apt/EAStringC.h"
#include "Apt/Assert.h"
#include <string.h>
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G006D3230 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x006D3230 size=87 name=?nameEquals@EAStringC@@QAE_NPBD@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
bool EAStringC::operator==(const char *other) const
{
    return strcmp(reinterpret_cast<const char *>(data + 1), other) == 0;
}

// FUNCTION: BFME2 0x006D3290 size=87 name=?nameDiffers@EAStringC@@QAE_NPBD@Z evidence=S:strong (position+fit) tier=B hypothesis:mm1-gap-unit
bool EAStringC::nameDiffers(const char *text)
{
    return !(*this == text);
}

// FUNCTION: BFME2 0x006D32F0 size=87 name=??MEAStringC@@QBE_NPBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool EAStringC::operator<(const char *other) const
{
    return strcmp(reinterpret_cast<const char *>(data + 1), other) < 0;
}

// FUNCTION: BFME2 0x006D3350 size=87 name=??NEAStringC@@QBE_NPBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool EAStringC::operator<=(const char *other) const
{
    return strcmp(reinterpret_cast<const char *>(data + 1), other) <= 0;
}

// FUNCTION: BFME2 0x006D33B0 size=87 name=??OEAStringC@@QBE_NPBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool EAStringC::operator>(const char *other) const
{
    return strcmp(reinterpret_cast<const char *>(data + 1), other) > 0;
}

// FUNCTION: BFME2 0x006D3410 size=87 name=??PEAStringC@@QBE_NPBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool EAStringC::operator>=(const char *other) const
{
    return strcmp(reinterpret_cast<const char *>(data + 1), other) >= 0;
}

// FUNCTION: BFME2 0x006D3470 size=29 name=?rva006D3470@EAStringC@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void EAStringC::rva006D3470()
{
    FreeData(data);
    data = &g_eaEmptyStringData;
    ++g_eaEmptyStringData.m_uRefCount;
}

// FUNCTION: BFME2 0x006D3490 size=125 name=?EqualsText@EAStringC@@QBE_NPBD@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
bool EAStringC::EqualsText(const char *pStrText) const
{
    if (!pStrText)
    {
        g_bfmeAptAssertAtE17734("pStrText != NULL", ".\\string\\EAString.inl", 0x3A6);
        if (g_bfmeAptBreakOnAssertAtDDC01C)
            APT_ASSERT_BREAK();
    }
    return strcmp(reinterpret_cast<const char *>(data + 1), pStrText) == 0;
}

// FUNCTION: BFME2 0x006D3510 size=71 name=?EqualsTextNoCase@EAStringC@@QBE_NPBD@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
bool EAStringC::EqualsTextNoCase(const char *pStrText) const
{
    if (!pStrText)
    {
        g_bfmeAptAssertAtE17734("pStrText != NULL", ".\\string\\EAString.inl", 0x3D1);
        if (g_bfmeAptBreakOnAssertAtDDC01C)
            APT_ASSERT_BREAK();
    }
    return _strcmpi(reinterpret_cast<const char *>(data + 1), pStrText) == 0;
}

// FUNCTION: BFME2 0x006D3560 size=57 name=?Equals@EAStringC@@QBE_NPBV1@@Z evidence=X:map request tier=B hypothesis:mm1-gap-unit
bool EAStringC::Equals(const EAStringC *other) const
{
    if (data->m_uSize != other->data->m_uSize)
        return false;
    if (data == other->data)
        return true;
    if (_strcmpi(reinterpret_cast<const char *>(data + 1),
                    reinterpret_cast<const char *>(other->data + 1)))
        return false;
    return true;
}
// FUNCTION: BFME2 0x006D35A0 size=107 name=?Compare@EAStringC@@QBEHPBD@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int EAStringC::Compare(const char *pStrText) const
{
    if (!pStrText)
    {
        g_bfmeAptAssertAtE17734("pStrText != NULL", ".\\string\\EAString.inl", 0x412);
        if (g_bfmeAptBreakOnAssertAtDDC01C)
            APT_ASSERT_BREAK();
    }
    return strcmp(reinterpret_cast<const char *>(data + 1), pStrText);
}

// FUNCTION: BFME2 0x006D3610 size=85 name=?Compare@EAStringC@@QBEHABV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int EAStringC::Compare(const EAStringC &other) const
{
    const StringDataC *ours = data;
    const StringDataC *theirs = other.data;
    if (ours == theirs)
        return 0;
    return strcmp(reinterpret_cast<const char *>(ours + 1),
                  reinterpret_cast<const char *>(theirs + 1));
}

// FUNCTION: BFME2 0x006D3670 size=66 name=?rva006D3670@EAStringC@@QBEHPBD@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int EAStringC::rva006D3670(const char *pStrText) const
{
    if (!pStrText)
    {
        g_bfmeAptAssertAtE17734("pStrText != NULL", ".\\string\\EAString.inl", 0x447);
        if (g_bfmeAptBreakOnAssertAtDDC01C)
            APT_ASSERT_BREAK();
    }
    return _strcmpi(reinterpret_cast<const char *>(data + 1), pStrText);
}

// FUNCTION: BFME2 0x006D36C0 size=36 name=?compare008B4260@EAStringC@@QBEHABU1@@Z evidence=S:strong (caller-this+position+layout) tier=B hypothesis:mm1-gap-unit
int EAStringC::rva006D36C0(const EAStringC &other) const
{
    const StringDataC *ours = data;
    const StringDataC *theirs = other.data;
    if (ours == theirs)
        return 0;
    return _strcmpi(reinterpret_cast<const char *>(ours + 1),
                    reinterpret_cast<const char *>(theirs + 1));
}

// FUNCTION: BFME2 0x006D36F0 size=82 name=?rva006D36F0@EAStringC@@QBE_NPBV1@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool EAStringC::rva006D36F0(const EAStringC *other) const
{
    if (data == other->data)
        return true;
    if (GetHashValue() != other->GetHashValue())
        return false;
    const int equal = _strcmpi(reinterpret_cast<const char *>(data + 1),
                 reinterpret_cast<const char *>(other->data + 1)) == 0;
    return equal != 0;
}

// FUNCTION: BFME2 0x006D3750 size=7 name=?GetLength@EAStringC@@QBEIXZ evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
unsigned int EAStringC::GetLength() const
{
    return data->m_uSize;
}
