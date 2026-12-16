// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000051DA name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "debug/Debug.h"
#include "Common/PooledString.h"
#include <wctype.h>
#include "Common/RGBAColorReal.h"
#include "Common/RGBAColorInt.h"
#include <string.h>
// FUNCTION: BFME2 0x000051DA size=125 name=??6@YAAAVDebug@@AAV0@ABURGBAColorReal@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Debug &operator<<(Debug &debug, const RGBAColorReal &color)
{
	debug << "(" << color.red << ", " << color.green << ", " << color.blue << ", " << color.alpha << ")";
	return debug;
}
// FUNCTION: BFME2 0x00005257 size=109 name=??6@YAAAVDebug@@AAV0@ABURGBAColorInt@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Debug &operator<<(Debug &debug, const RGBAColorInt &color)
{
	debug << "(" << color.red << ", " << color.green << ", " << color.blue << ", " << color.alpha << ")";
	return debug;
}
// FUNCTION: BFME2 0x000052C4 size=14 name=?Rva000052C4LengthOrZero@@YAIPBD@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
unsigned int Rva000052C4LengthOrZero(const char *text)
{
	unsigned int length = 0;
	if (text)
		length = strlen(text);
	return length;
}
// FUNCTION: BFME2 0x000052D2 size=15 name=?Rva000052D2WideLengthOrZero@@YAIPBG@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
unsigned int Rva000052D2WideLengthOrZero(const unsigned short *text)
{
	unsigned int length = 0;
	if (text)
		length = wcslen(text);
	return length;
}
// FUNCTION: BFME2 0x000052E1 size=23 name=?rva000052E1CompareBytes@@YGHPBX0I@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int __stdcall rva000052E1CompareBytes(const void *a, const void *b, unsigned int count)
{
	return memcmp(a, b, count);
}
// FUNCTION: BFME2 0x000052F8 size=52 name=?compare@WideCharCompare@@QBEHPBG0H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int WideCharCompare::compare(const unsigned short *a, const unsigned short *b, int count) const
{
	for (; count > 0; ++a, ++b, --count)
	{
		if (*a != *b)
			return *a - *b;
	}
	return 0;
}
// FUNCTION: BFME2 0x0000532C size=24 name=?rva0000532CCompareBytes@@YGHPBX0I@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int __stdcall rva0000532CCompareBytes(const void *a, const void *b, unsigned int count)
{
	return _memicmp(a, b, count);
}
// FUNCTION: BFME2 0x00005344 size=80 name=?compareNoCase@WideCharCompare@@QBEHPBG0H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int WideCharCompare::compareNoCase(const unsigned short *a, const unsigned short *b, int count) const
{
	for (; count > 0; ++a, ++b, --count)
	{
		unsigned short ca = towlower(*a);
		unsigned short cb = towlower(*b);
		if (ca != cb)
			return ca - cb;
	}
	return 0;
}
