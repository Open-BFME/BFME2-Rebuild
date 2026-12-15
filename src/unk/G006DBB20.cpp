// cl: /O2 /G6
#include "Apt/AptValue.h"
#include "Apt/Assert.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G006DBB20 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x006DBB20 size=12 name=?getRefCount@AptValue@@QBEIXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int AptValue::getRefCount() const
{
	return mValueBitfield.mRefCount;
}
// FUNCTION: BFME2 0x006DBB30 size=7 name=?getVtblIndex@AptValue@@QBE?AW4AptVirtualFunctionTable_Indices@@XZ evidence=S:strong (caller-this-common-base+position+layout) tier=B hypothesis:mm1-gap-unit
AptVirtualFunctionTable_Indices AptValue::getVtblIndex() const
{
	return mValueBitfield.mType;
}
// FUNCTION: BFME2 0x006DBB50 size=10 name=?getGCRootCount@AptValue@@QBEIXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
unsigned int AptValue::getGCRootCount() const
{
	return mValueBitfield.mGCRootCount;
}
// FUNCTION: BFME2 0x006DBB70 size=75 name=?setRefCount@AptValue@@AAEXI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptValue::setRefCount(unsigned int count)
{
    if (count > 0xFFF) {
        g_bfmeAptAssertAtE17734("false", "c:\\projects\\bfme2patch103\\bfme2\\code\\libraries\\source\\apt\\AptValue/AptValue.inl", 0x12a);
        if (g_bfmeAptBreakOnAssertAtDDC01C) __debugbreak();
        count = 0xFFF;
    }
    mValueBitfield.mRefCount = count;
}
// FUNCTION: BFME2 0x006DBBC0 size=106 name=?setVtblIndex@AptValue@@AAEXW4AptVirtualFunctionTable_Indices@@@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void AptValue::setVtblIndex(AptVirtualFunctionTable_Indices n)
{
    if (!(n > AptVFT_xxx)) {
        g_bfmeAptAssertAtE17734("n > AptVFT_xxx", "c:\\projects\\bfme2patch103\\bfme2\\code\\libraries\\source\\apt\\AptValue/AptValue.inl", 0x146);
        if (g_bfmeAptBreakOnAssertAtDDC01C) __debugbreak();
    }
    if (!(n < AptVFT_NumVFTs)) {
        g_bfmeAptAssertAtE17734("n < AptVFT_NumVFTs", "c:\\projects\\bfme2patch103\\bfme2\\code\\libraries\\source\\apt\\AptValue/AptValue.inl", 0x147);
        if (g_bfmeAptBreakOnAssertAtDDC01C) __debugbreak();
    }
    mValueBitfield.mType = n;
}
// FUNCTION: BFME2 0x006DBC30 size=30 name=?setIsDefined@AptValue@@QAEX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptValue::setIsDefined(bool defined)
{
	mValueBitfield.mIsDefined = defined ? 1 : 0;
}
// FUNCTION: BFME2 0x006DBC50 size=29 name=?setGCMark@AptValue@@QAEX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptValue::setGCMark(bool mark)
{
	mValueBitfield.mGCMark = mark ? 1 : 0;
}
// FUNCTION: BFME2 0x006DBC70 size=73 name=?setGCRootCount@AptValue@@QAEXI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptValue::setGCRootCount(unsigned int nRoot)
{
    if (!(nRoot <= 0x7F)) {
        g_bfmeAptAssertAtE17734("(nRoot >= 0) && (nRoot <= MAX_GCROOT)", "c:\\projects\\bfme2patch103\\bfme2\\code\\libraries\\source\\apt\\AptValue/AptValue.inl", 0x190);
        if (g_bfmeAptBreakOnAssertAtDDC01C) __debugbreak();
    }
    mValueBitfield.mGCRootCount = nRoot;
}
// FUNCTION: BFME2 0x006DBCC0 size=100 name=?incrementGCRootCount@AptValue@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptValue::incrementGCRootCount()
{
    if (!(mValueBitfield.mGCRootCount < 0x7F)) {
        g_bfmeAptAssertAtE17734("mValueBitfield.mnGCRootCount < MAX_GCROOT", "c:\\projects\\bfme2patch103\\bfme2\\code\\libraries\\source\\apt\\AptValue/AptValue.inl", 0x1a9);
        if (g_bfmeAptBreakOnAssertAtDDC01C) __debugbreak();
    }
    if (mValueBitfield.mGCRootCount < 0x7F)
        ++mValueBitfield.mGCRootCount;
}
// FUNCTION: BFME2 0x006DBD30 size=78 name=?decrementGCRootCount@AptValue@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptValue::decrementGCRootCount()
{
    if (!(mValueBitfield.mGCRootCount > 0)) {
        g_bfmeAptAssertAtE17734("mValueBitfield.mnGCRootCount > 0", "c:\\projects\\bfme2patch103\\bfme2\\code\\libraries\\source\\apt\\AptValue/AptValue.inl", 0x1c5);
        if (g_bfmeAptBreakOnAssertAtDDC01C) __debugbreak();
    }
    if (mValueBitfield.mGCRootCount > 0)
        --mValueBitfield.mGCRootCount;
}
// FUNCTION: BFME2 0x006DBD80 size=5 name=?SetDestroyedGC@AptValue@@AAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptValue::SetDestroyedGC()
{
	mValueBitfield.mDestroyedGC = 1;
}
// FUNCTION: BFME2 0x006DBD90 size=5 name=?clear@Rva006DBD90DwordMask@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006DBDA0 size=10 name=?get@Rva006DBDA0ShrNAndField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006DBDB0 size=5 name=?apply@Rva006DBDB0DwordOrSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void AptValue::SetReleaseAtEnd()
{
	mValueBitfield.mReleaseAtEnd = 1;
}
// FUNCTION: BFME2 0x006DBDC0 size=5 name=?clear@AptValue@@QAEXXZ evidence=S:strong (caller-this+position+layout) tier=B hypothesis:mm1-gap-unit
void AptValue::ClearReleaseAtEnd()
{
	mValueBitfield.mReleaseAtEnd = 0;
}
// FUNCTION: BFME2 0x006DBDD0 size=10 name=?get@AptValue@@QBEHXZ evidence=S:strong (caller-this+position+layout) tier=B hypothesis:mm1-gap-unit
int AptValue::IsReleaseAtEnd() const
{
	return mValueBitfield.mReleaseAtEnd;
}
// FUNCTION: BFME2 0x006DBDE0 size=110 name=?isXmlNode@AptValue@@QBE_NXZ evidence=X:map request (no_map_row, vtable split, 1 refs) tier=B hypothesis:mm1-gap-unit
bool AptValue::isXmlNode() const
{
    if (!this) {
        g_bfmeAptAssertAtE17734("this", "c:\\projects\\bfme2patch103\\bfme2\\code\\libraries\\source\\apt\\AptValue/AptValue.inl", 0x515);
        if (g_bfmeAptBreakOnAssertAtDDC01C) __debugbreak();
    }
    if (!(mValueBitfield.mType < AptVFT_NumVFTs)) {
        g_bfmeAptAssertAtE17734("getVtblIndex() < AptVFT_NumVFTs", "c:\\projects\\bfme2patch103\\bfme2\\code\\libraries\\source\\apt\\AptValue/AptValue.inl", 0x516);
        if (g_bfmeAptBreakOnAssertAtDDC01C) __debugbreak();
    }
    return mValueBitfield.mType == AptVFT_XmlNode;
}
// FUNCTION: BFME2 0x006DBE50 size=110 name=?isXml@AptValue@@QBE_NXZ evidence=X:map request (no_map_row, vtable split, 1 refs) tier=B hypothesis:mm1-gap-unit
bool AptValue::isXml() const
{
    if (!this) {
        g_bfmeAptAssertAtE17734("this", "c:\\projects\\bfme2patch103\\bfme2\\code\\libraries\\source\\apt\\AptValue/AptValue.inl", 0x52f);
        if (g_bfmeAptBreakOnAssertAtDDC01C) __debugbreak();
    }
    if (!(mValueBitfield.mType < AptVFT_NumVFTs)) {
        g_bfmeAptAssertAtE17734("getVtblIndex() < AptVFT_NumVFTs", "c:\\projects\\bfme2patch103\\bfme2\\code\\libraries\\source\\apt\\AptValue/AptValue.inl", 0x530);
        if (g_bfmeAptBreakOnAssertAtDDC01C) __debugbreak();
    }
    return mValueBitfield.mType == AptVFT_Xml;
}
// FUNCTION: BFME2 0x006DBEC0 size=110 name=?isXmlAttributes@AptValue@@QBE_NXZ evidence=X:map request (no_map_row, vtable split, 1 refs) tier=B hypothesis:mm1-gap-unit
bool AptValue::isXmlAttributes() const
{
    if (!this) {
        g_bfmeAptAssertAtE17734("this", "c:\\projects\\bfme2patch103\\bfme2\\code\\libraries\\source\\apt\\AptValue/AptValue.inl", 0x549);
        if (g_bfmeAptBreakOnAssertAtDDC01C) __debugbreak();
    }
    if (!(mValueBitfield.mType < AptVFT_NumVFTs)) {
        g_bfmeAptAssertAtE17734("getVtblIndex() < AptVFT_NumVFTs", "c:\\projects\\bfme2patch103\\bfme2\\code\\libraries\\source\\apt\\AptValue/AptValue.inl", 0x54a);
        if (g_bfmeAptBreakOnAssertAtDDC01C) __debugbreak();
    }
    return mValueBitfield.mType == AptVFT_XmlAttributes;
}
