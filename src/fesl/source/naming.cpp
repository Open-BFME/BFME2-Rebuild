// cl: /O2 /G6 /EHsc- /GS
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O00666EC0 name-evidence=F
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <string.h>
#include "fesl/BfmeThingBZD.h"
#include "fesl/BfmeThingCEB.h"

// FUNCTION: BFME2 0x00666F40 size=149 name=?bfmeAllocABD@BfmeHostABD@@QAEHPBDPAX11@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00666FE0 size=120 name=?bfmeFlushVQB@BfmeHubVQB@@QAEXH@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00667060 size=341 name=?build@Rva007FAB30Context@@QAEXPBD00PAX11@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x006671C0 size=25 name=?prepareAndCall@Rva007FAC90CallWrapper@@QAEHPAX0@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x006671E0 size=22 name=?forward@Rva007FACB0Owner@@QAEHPAX0@Z evidence=?:placeholder tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00667200 size=36 name=?bfmeGoBZD@BfmeThingBZD@@QAEXPBDH@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
void BfmeThingBZD::bfmeGoBZD(const char *text, int value)
{
	strncpy(m_text, text, sizeof(m_text));
	m_value = value;
}

// FUNCTION: BFME2 0x00667230 size=39 name=?bfmeGoCEB@BfmeThingCEB@@QAEXPBDH@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
void BfmeThingCEB::bfmeGoCEB(const char *text, int value)
{
	strncpy(m_text, text, sizeof(m_text));
	m_value = value;
}

// FUNCTION: BFME2 0x00667280 size=33 name=?bfmeGoDGG@@YAPAVBfmeThingDGG@@PAX@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x006672B0 size=36 name=?bfmeKillVF@BfmeThingVF@@QAEPAXH@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
