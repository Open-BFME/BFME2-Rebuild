// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G003304A4 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/CameraAnimationList.h"

// FUNCTION: BFME2 0x003304A4 size=132 name=?writeDataChunk@Rva003304A4CameraAnimationList@@QAEXPAVDataChunkOutput@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva003304A4CameraAnimationList::writeDataChunk(DataChunkOutput *output)
{
	output->openDataChunk("CameraAnimationList", 3);
	output->writeInt(m_animations.size());
	for (std::vector<CameraAnimation *>::iterator it = m_animations.begin(); it != m_animations.end(); ++it)
	{
		{
			Rva003304A4TypeTagWriter writer(output);
			(*it)->accept(&writer);
		}
		(*it)->writeDataChunk(output);
	}
	output->closeDataChunk();
}
