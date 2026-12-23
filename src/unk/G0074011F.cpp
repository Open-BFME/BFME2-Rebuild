// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0074011F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/W3DBridgeBuffer.h"
#include "WW3D2/VertexBufferClass.h"
#include "WW3D2/IndexBufferClass.h"
// FUNCTION: BFME2 0x0074011F size=43 name=?rva0074011F@Rva0074011F@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void W3DBridgeBuffer::freeBridgeBuffers(void)
{
	if (m_vertexBridge) {
		m_vertexBridge->Release_Ref();
		m_vertexBridge = NULL;
	}
	if (m_indexBridge) {
		m_indexBridge->Release_Ref();
		m_indexBridge = NULL;
	}
}

// FUNCTION: BFME2 0x0074014A size=13 name=?set@Rva0074014AByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
