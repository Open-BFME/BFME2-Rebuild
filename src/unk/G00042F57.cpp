// dxsdk
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00042F57 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "G00042F57Types.h"

// FUNCTION: BFME2 0x00042F57 size=8 name=?enable@Rva00042F57ByteOneSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00042F57ByteOneSetter::enable()
{
	flag = 1;
}

// FUNCTION: BFME2 0x00042F5F size=8 name=?enable@Rva00042F5FByteOneSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00042F5FByteOneSetter::enable()
{
	flag = 1;
}

// FUNCTION: BFME2 0x00042F67 size=6 name=?Rva00042F67Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00042F6D size=6 name=?Rva00042F6DGet@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "WW3D2/dxwrapper.h"
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
const DX8Caps *(*DXWrapperGetCurrentCaps)() = &DXWrapper::Get_Current_Caps;

// FUNCTION: BFME2 0x00042F73 size=13 name=?DX8_ErrorCode@@YAXI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void DX8_ErrorCode(unsigned result)
{
	if (result != 0)
	{
		Log_DX8_ErrorCode(result);
	}
}

// FUNCTION: BFME2 0x00042F80 size=12 name=?enter@Rva00042F80LockReceiver@@QAEAAU1@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00042F91 size=7 name=?get@Rva00042F91FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
float Rva00042F91FloatField::get() const
{
	return value;
}

// FUNCTION: BFME2 0x00042F98 size=7 name=?get@Rva00042F98DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00042F98DwordField::get() const
{
	return value;
}

// FUNCTION: BFME2 0x00042F9F size=7 name=?get@Rva00042F9FDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00042F9FDwordField::get() const
{
	return value;
}

// FUNCTION: BFME2 0x00042FA6 size=7 name=?get@Rva00042FA6DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva00042FA6DwordField::get() const
{
	return value;
}

// FUNCTION: BFME2 0x00042FAD size=13 name=?set@Rva00042FADDwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00042FADDwordSlot::set(int newValue)
{
	value = newValue;
}

// FUNCTION: BFME2 0x00042FBA size=13 name=?set@Rva00042FBABByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00042FBABByteSlot::set(unsigned char newValue)
{
	value = newValue;
}

// FUNCTION: BFME2 0x00042FC7 size=29 name=?rva00042FC7@Rva00042FC7@@QAEXABUGapTriple@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00042FC7::rva00042FC7(const GapTriple &source)
{
	GapTriple *destination = &triple;
	destination->first = source.first;
	destination->second = source.second;
	destination->third = source.third;
}

