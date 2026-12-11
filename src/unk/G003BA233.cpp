// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003BA233 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/GlobalData.h"
#include "GameLogic/Module/ProductionUpdate.h"

void ConvertShortMapPathToLongMapPath(AsciiString &shortPath, AsciiString &longPath);

// FUNCTION: BFME2 0x003BA233 size=63 name=?parseFile@@YAHQAPADH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int parseFile(char *args[], int num)
{
	if (TheWritableGlobalData && num > 1)
	{
		TheWritableGlobalData->m_initialFile.set(args[1]);
		ConvertShortMapPathToLongMapPath(TheWritableGlobalData->m_initialFile, TheWritableGlobalData->m_unk0xAB8);
	}
	return 2;
}

// FUNCTION: BFME2 0x003BA272 size=76 name=?parseResumeGame@@YAHQAPADH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int parseResumeGame(char *args[], int num)
{
	if (TheWritableGlobalData && num > 1)
	{
		TheWritableGlobalData->m_unk0xAC4[0] = 1;
		TheWritableGlobalData->m_initialFile.set(args[1]);
		ConvertShortMapPathToLongMapPath(TheWritableGlobalData->m_initialFile, TheWritableGlobalData->m_unk0xAB8);
	}
	return 2;
}

// FUNCTION: BFME2 0x003BA2BE size=76 name=?Rva003BA2BEParse@@YAHQAPADH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva003BA2BEParse(char *args[], int num)
{
	if (TheWritableGlobalData && num > 1)
	{
		TheWritableGlobalData->m_unk0xAC4[1] = 1;
		TheWritableGlobalData->m_initialFile.set(args[1]);
		ConvertShortMapPathToLongMapPath(TheWritableGlobalData->m_initialFile, TheWritableGlobalData->m_unk0xAB8);
	}
	return 2;
}

// FUNCTION: BFME2 0x003BA30A size=62 name=?Rva003BA30AParse@@YAHQAPADH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva003BA30AParse(char *args[], int num)
{
	if (TheWritableGlobalData && num >= 2)
	{
		TheWritableGlobalData->m_mapName.set(args[1]);
		ConvertShortMapPathToLongMapPath(TheWritableGlobalData->m_mapName, TheWritableGlobalData->m_unk0xAB8);
		return 2;
	}
	return 1;
}

// FUNCTION: BFME2 0x003BA348 size=403 name=?parseMod@@YAHQAPADH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003BA4DB size=92 name=?rva003BA4DB@@YAHPAURva003BA4DBArg@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003BA537 size=101 name=?rva003BA537@@YAHPAURva003BA537Arg@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003BA59C size=13 name=?set@Rva003BA59CByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003BA5A9 size=13 name=?set@Rva003BA5A9ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003BA5B6 size=13 name=?set@Rva003BA5B6ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003BA5C3 size=13 name=?set@Rva003BA5C3ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003BA5D0 size=13 name=?set@ProductionUpdate@@UAEXE@Z evidence=X:proven (vtable) tier=B hypothesis:mm1-gap-unit
void ProductionUpdate::set(UnsignedByte value)
{
	m_unk0x13C = value;
}

// FUNCTION: BFME2 0x003BA5DD size=21 name=?rva003BA5DD@GameLogic@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003BA5F2 size=7 name=?get@Rva003BA5F2DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
