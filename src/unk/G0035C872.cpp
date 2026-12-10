// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0035C872 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#define _WCTYPE_INLINE_DEFINED
#include <wctype.h>

// FUNCTION: BFME2 0x0035C872 size=231 name=?GadgetTextEntryValidateCharacter@@YA_NGC@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool GadgetTextEntryValidateCharacter(unsigned short ch, signed char flags)
{
	// Thai script is never accepted.
	if ((ch >= 0x0E01 && ch <= 0x0E3A) || (ch >= 0x0E3F && ch <= 0x0E5B))
		return false;

	if ((flags & 0x80) && ch == L' ')
		goto accept;
	if ((flags & 0x01) && ch == L' ')
		return false;
	if ((flags & 0x02) && ch == L'%')
		return false;
	if (flags & 0x04)
	{
		if (ch < 0x22 || ch > 0x7E || ch == L'\\')
			return false;
	}
	if (flags & 0x08)
	{
		if (ch == L'*' || ch == L'?' || ch == L':' || ch == L'\\' || ch == L'/' || ch == L'"' || ch == L'<' || ch == L'>' || ch == L'|')
			return false;
	}
	if ((flags & 0x10) && !iswascii(ch))
		return false;
	if ((flags & 0x20) && !iswdigit(ch))
		return false;
	if ((flags & 0x40) && !iswalnum(ch))
		return false;
accept:
	return true;
}
