// cl: /O2 /G6
#include "Apt/AptMath.h"
#include "Apt/DogmaAllocator.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G006E0020 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x006E0020 size=55 name=?ClipStackShutdown@AptMath@@SAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void AptMath::ClipStackShutdown()
{
	if (m_pClipStack)
		g_pDogmaPoolManager->freeBlock(m_pClipStackBlock, m_nStackCapacity * sizeof(ClipTransform_t) + 0x10);
	m_pClipStack = 0;
}
// FUNCTION: BFME2 0x006E0060 size=15 name=?set@Rva006E0060Flags@@QAEXI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006E0070 size=17 name=?clear@Rva006E0060Flags@@QAEXI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x006E0090 size=10 name=?test@Rva006E0060Flags@@QBEII@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
