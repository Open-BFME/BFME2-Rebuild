// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001022F5 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/PostEffectManager.h"

// FUNCTION: BFME2 0x001022F5 size=42 name=?rva001022F5@Rva001022F5@@QAEEABVAsciiString@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
UnsignedByte PostEffectManager::setEffect(const AsciiString &name)
{
	reset();
	m_current = createEffect(name);
	if (m_current)
		m_current->activate();
	return m_current != NULL;
}

// FUNCTION: BFME2 0x0010231F size=229 name=?rva0010231F@Rva0010225F@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
