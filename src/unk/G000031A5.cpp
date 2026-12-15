// platformsdk
#include <windows.h>
#include <math.h>
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000031A5 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x000031A5 size=55 name=?AtlA2WHelper@@YGPAGPAGPBDHI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
LPWSTR WINAPI AtlA2WHelper(LPWSTR lpw, LPCSTR lpa, int nChars, UINT acp)
{
	if (lpw == NULL || lpa == NULL)
		return NULL;
	lpw[0] = '\0';
	int ret = MultiByteToWideChar(acp, 0, lpa, -1, lpw, nChars);
	if (ret == 0)
		return NULL;
	return lpw;
}

// FUNCTION: BFME2 0x000031DC size=56 name=?AtlW2AHelper@@YGPADPADPBGHI@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
LPSTR WINAPI AtlW2AHelper(LPSTR lpa, LPCWSTR lpw, int nChars, UINT acp)
{
	if (lpa == NULL || lpw == NULL)
		return NULL;
	lpa[0] = '\0';
	int ret = WideCharToMultiByte(acp, 0, lpw, -1, lpa, nChars, NULL, NULL);
	if (ret == 0)
		return NULL;
	return lpa;
}
// FUNCTION: BFME2 0x00003214 size=19 name=?_AtlRaiseException@ATL@@YAXKK@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00003227 size=20 name=??0CComCriticalSection@ATL@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0000323B size=80 name=?Init@CComCriticalSection@ATL@@QAEJXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0000328B size=10 name=?Term@CComCriticalSection@ATL@@QAEJXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00003295 size=35 name=_AtlWinModuleInit@4 evidence=L:vendored=atl-7.1 tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000032B8 size=17 name=?Rva000032B8@@YANM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
double Rva000032B8(float value)
{
	return fabs(value);
}
// FUNCTION: BFME2 0x000032C9 size=17 name=?Rva000032C9@@YANM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
double Rva000032C9(float value)
{
	return sqrt(value);
}
// FUNCTION: BFME2 0x000032DA size=62 name=?_AtlInstallStringThunk@ATL@@YAXPAPAXPAX1@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
