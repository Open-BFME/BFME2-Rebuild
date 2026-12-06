// cl: /O2 /G6 /DNDEBUG /MD
// cl-arch: x87
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G006D2D90 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Apt/Assert.h"
#include "Apt/EAStringC.h"
#include "Apt/DogmaAllocator.h"
#include <string.h>

extern const unsigned char g_aptValueSizeByType[47];
extern unsigned char snOffsetToNext;
extern unsigned char snOffsetToStoreSize;
extern unsigned char snMinValueSize;
extern unsigned int snMaxValueSize;
extern unsigned char snOffsetToCapacity;

// FUNCTION: BFME2 0x006D2D90 size=89 name=?initValueSizes@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void initValueSizes()
{
    snOffsetToNext = 0;
    snOffsetToStoreSize = 4;
    snOffsetToCapacity = 8;
    unsigned int maxSize = 0;
    unsigned int minSize = 1000000;
    int type = 1;
    do
    {
        unsigned int size = g_aptValueSizeByType[type];
        if (size > maxSize)
            maxSize = size;
        if (size < minSize)
            minSize = size;
        ++type;
    } while (type < 47);
    snMaxValueSize = maxSize;
    if (minSize < 12)
        minSize = 12;
    snMinValueSize = static_cast<unsigned char>(minSize);
}

// FUNCTION: BFME2 0x006D2DF0 size=7 name=?GetInternalMaxSize@EAStringC@@QBEIXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int EAStringC::GetInternalMaxSize() const
{
    return data->m_uMaxSize;
}

// FUNCTION: BFME2 0x006D2E00 size=14 name=?setCapacityWord_Rva006D2E00@EAStringC@@QAEXI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void EAStringC::setCapacityWord_Rva006D2E00(unsigned int capacity)
{
    data->m_uMaxSize = static_cast<unsigned short>(capacity);
}

// FUNCTION: BFME2 0x006D2E10 size=6 name=?GetInternalRefCount@EAStringC@@QBEIXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int EAStringC::GetInternalRefCount() const
{
    return data->m_uRefCount;
}

// FUNCTION: BFME2 0x006D2E20 size=80 name=?SetInternalRefCount@EAStringC@@QAEXI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void EAStringC::SetInternalRefCount(unsigned int value)
{
    if (value > 0xFFFF)
    {
        g_bfmeAptAssertAtE17734("uRefCount <= 0xffff", ".\\string\\EAString.inl", 0xB1);
        if (g_bfmeAptBreakOnAssertAtDDC01C)
            APT_ASSERT_BREAK();
    }
    data->m_uRefCount = static_cast<unsigned short>(value);
}

// FUNCTION: BFME2 0x006D2E70 size=60 name=?rva006D2E70@EAStringC@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void EAStringC::rva006D2E70()
{
    if (data != &g_eaEmptyStringData && data->m_uRefCount > 0xfffe)
    {
        g_bfmeAptAssertAtE17734("m_pData->m_uRefCount <= 0xfffe", ".\\string\\EAString.inl", 0xE1);
        if (g_bfmeAptBreakOnAssertAtDDC01C)
            APT_ASSERT_BREAK();
    }
    ++data->m_uRefCount;
}

// FUNCTION: BFME2 0x006D2EB0 size=118 name=?FreeData@EAStringC@@SAXPAVStringDataC@1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void EAStringC::FreeData(StringDataC *pData)
{
    if (pData->m_uRefCount < 1)
    {
        g_bfmeAptAssertAtE17734("pData->m_uRefCount >= 1", ".\\string\\EAString.inl", 0xF9);
        if (g_bfmeAptBreakOnAssertAtDDC01C)
            APT_ASSERT_BREAK();
    }
    --pData->m_uRefCount;
    if (pData->m_uRefCount == 0)
    {
        if (pData == &g_eaEmptyStringData)
        {
            g_bfmeAptAssertAtE17734("(char *)pData != s_EmptyInternalData", ".\\string\\EAString.inl", 0xFD);
            if (g_bfmeAptBreakOnAssertAtDDC01C)
                APT_ASSERT_BREAK();
        }
        g_pDogmaPoolManager->freeBlock(pData, pData->m_uMaxSize + sizeof(StringDataC) + 1);
    }
}

// FUNCTION: BFME2 0x006D2F30 size=14 name=?IsEmpty@EAStringC@@QBE_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool EAStringC::IsEmpty() const
{
    int empty = data == &g_eaEmptyStringData;
    return empty != 0;
}

// FUNCTION: BFME2 0x006D2F40 size=70 name=?GetHashValue@EAStringC@@QBEGXZ evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
unsigned short EAStringC::GetHashValue() const
{
    if (data->m_uHash == 0)
    {
        g_bfmeAptAssertAtE17734("m_pData->m_uHash != 0", ".\\string\\EAString.inl", 0x184);
        if (g_bfmeAptBreakOnAssertAtDDC01C)
            APT_ASSERT_BREAK();
    }
    return data->m_uHash;
}

// FUNCTION: BFME2 0x006D2FA0 size=18 name=?initializeEmpty_Rva006D2FA0@EAStringC@@QAEPAV1@I@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
EAStringC *EAStringC::initializeEmpty_Rva006D2FA0(unsigned int)
{
    data = &g_eaEmptyStringData;
    g_eaEmptyStringData.m_uRefCount++;
    return this;
}

// FUNCTION: BFME2 0x006D2FC0 size=70 name=??0EAStringC@@QAE@ABV0@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
EAStringC::EAStringC(const EAStringC &other)
{
    StringDataC *otherData = other.data;
    data = otherData;
    if (otherData != &g_eaEmptyStringData)
    {
        if (!(otherData->m_uRefCount <= 0xFFFE))
        {
            g_bfmeAptAssertAtE17734("m_pData->m_uRefCount <= 0xfffe", ".\\string\\EAString.inl", 0xE1);
            if (g_bfmeAptBreakOnAssertAtDDC01C)
                APT_ASSERT_BREAK();
        }
    }
    data->m_uRefCount++;
}

// FUNCTION: BFME2 0x006D3010 size=10 name=??1EAStringC@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
EAStringC::~EAStringC()
{
    FreeData(data);
}

// FUNCTION: BFME2 0x006D3020 size=14 name=?GetAt@EAStringC@@QBEHH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int EAStringC::GetAt(int index) const
{
    const signed char *text = reinterpret_cast<const signed char *>(data + 1);
    return text[index];
}

// FUNCTION: BFME2 0x006D3030 size=85 name=??4EAStringC@@QAEAAV0@ABV0@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
EAStringC &EAStringC::operator=(const EAStringC &other)
{
    const EAStringC *source = &other;
    if (source->data != &g_eaEmptyStringData)
    {
        if (!(source->data->m_uRefCount <= 0xFFFE))
        {
            g_bfmeAptAssertAtE17734("m_pData->m_uRefCount <= 0xfffe", ".\\string\\EAString.inl", 0xE1);
            if (g_bfmeAptBreakOnAssertAtDDC01C)
                APT_ASSERT_BREAK();
        }
    }
    source->data->m_uRefCount++;
    FreeData(data);
    data = source->data;
    return *this;
}

// FUNCTION: BFME2 0x006D3090 size=56 name=?IsEqualTo@EAStringC@@QBE_NPBV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool EAStringC::IsEqualTo(const EAStringC *other) const
{
    unsigned int size = data->m_uSize;
    if (size != other->data->m_uSize)
        return false;
    if (data == other->data)
        return true;
    return memcmp(data + 1, other->data + 1, size) == 0;
}

// FUNCTION: BFME2 0x006D30D0 size=83 name=??9EAStringC@@QBE_NPBV0@@Z evidence=X:map request tier=B hypothesis:mm1-gap-unit
bool EAStringC::operator!=(const EAStringC *other) const
{
    bool equal;
    unsigned int size = data->m_uSize;
    if (size != other->data->m_uSize)
        equal = false;
    else if (data == other->data)
        equal = true;
    else
        equal = memcmp(data + 1, other->data + 1, size) == 0;
    return !equal;
}
