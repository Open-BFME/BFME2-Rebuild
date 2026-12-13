// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00605324 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#include <ctype.h>
#include <string.h>

// FUNCTION: BFME2 0x00605324 size=65 name=?Rva00605324@@YAXPAD@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00605324(char *path)
{
	char *p;
	for (p = path; *p; ++p)
	{
		if (*p == '/')
			*p = '\\';
		else
			*p = tolower(*p);
	}
	while (p > path && p[-1] == '\\')
		--p;
	*p = 0;
}

// FUNCTION: BFME2 0x00605365 size=72 name=?Rva00605365@@YAPADPAD@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
char *Rva00605365(char *path)
{
	char *p;
	for (p = path; *p; ++p)
	{
		if (*p == '/')
			*p = '\\';
		else
			*p = tolower(*p);
	}
	while (p > path && p[-1] != '\\')
		--p;
	if (p != path)
		p[-1] = 0;
	return p;
}

// FUNCTION: BFME2 0x006053AD size=42 name=?Rva006053AD@@YAPADPAD@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
char *Rva006053AD(char *path)
{
	char *p = path;
	while (*p)
		++p;
	while (p > path && p[-1] != '\\')
		--p;
	if (p != path)
		p[-1] = 0;
	return p;
}

// FUNCTION: BFME2 0x006053D7 size=141 name=?Rva006053D7@@YA_NPBD0@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// The wildcard test of Zero Hour's SearchStringMatches (ArchiveFile.cpp), on C strings.
bool Rva006053D7(const char *name, const char *pattern)
{
	if (strlen(name) == 0)
	{
		if (strlen(pattern) == 0)
			return true;
		return false;
	}
	if (strlen(pattern) == 0)
		return false;

	while (*name == *pattern || *pattern == '?' || *pattern == '*')
	{
		if (*name == *pattern || *pattern == '?')
		{
			++name;
			++pattern;
		}
		else if (*pattern == '*')
		{
			++pattern;
			if (*pattern == 0)
				return true;
			while (*name != 0)
			{
				if (Rva006053D7(name, pattern))
					return true;
				++name;
			}
		}
		if (*name == 0)
		{
			if (*pattern == 0)
				return true;
			return false;
		}
		if (*pattern == 0)
			return false;
	}
	return false;
}

// FUNCTION: BFME2 0x006054AF size=56 name=?rva006054AF@Rva006054AF@@QAEPAXPBD@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
