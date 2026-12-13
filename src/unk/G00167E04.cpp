#include "WW3D2/Rva00167E77.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00167E04 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00167E04 size=24 name=?rva00167E04@Rva00167E04@@QAEXABUGapWords3@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00167E04::rva00167E04(const GapWords3 &value)
{
	words.a = value.a;
	words.b = value.b;
	words.c = value.c;
}
// FUNCTION: BFME2 0x00167E1C size=14 name=?set@Rva00167E1C@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00167E1C::set(int value)
{
	flag = value != 0;
}
// FUNCTION: BFME2 0x00167E77 size=15 name=?rva00167E77@Rva00167E77@@QBE?AUGapHandle@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
GapHandle Rva00167E77::rva00167E77() const
{
	return handle;
}
// FUNCTION: BFME2 0x00167E86 size=29 name=?rva00167E86@Rva00167E86@@QBEXAAUGapFloat3@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00167E86::rva00167E86(GapFloat3 &out) const
{
	const GapFloat3 &v = vec;
	out.x = v.x;
	out.y = v.y;
	out.z = v.z;
}
// FUNCTION: BFME2 0x00167EA3 size=7 name=?get@Rva00167EA3FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
float Rva00167EA3FloatField::get() const
{
	return value;
}
// FUNCTION: BFME2 0x00167EAA size=8 name=?get@Rva00167EAAMovzxByteField@@QBEIXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
unsigned int Rva00167EAAMovzxByteField::get() const
{
	return value;
}
// FUNCTION: BFME2 0x00167EB2 size=7 name=?get@Rva00167EB2FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
float Rva00167EB2FloatField::get() const
{
	return value;
}
// FUNCTION: BFME2 0x00167EC4 size=13 name=?Set_Shader@Rva001684D6@@QAEXVShaderClass@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00167ED1 size=7 name=?get@Rva00167ED1FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
float Rva00167ED1FloatField::get() const
{
	return value;
}
// FUNCTION: BFME2 0x00167ED8 size=32 name=?rva00167ED8@Rva00167ED8@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00167ED8::rva00167ED8(float v)
{
	float clamped = v > 0.0f ? v : 0.0f;
	flags &= ~2;
	value = clamped;
}
// FUNCTION: BFME2 0x00167EF8 size=29 name=?rva00167EF8@SidesList@@QAEXABURva00167EF8Rec@@@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00167F15 size=17 name=?set@Rva00167F15FloatField@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00167F15FloatField::set(float v)
{
	value = v;
}
// FUNCTION: BFME2 0x00167F26 size=17 name=?rva00167F26@Rva00167E77@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00167E77::rva00167F26(int value)
{
	flag = value != 0;
}
// FUNCTION: BFME2 0x00167F37 size=17 name=?set@Rva00167F37FloatField@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00167F37FloatField::set(float v)
{
	value = v;
}
