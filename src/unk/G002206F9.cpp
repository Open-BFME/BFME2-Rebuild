// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002206F9 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/ArmySummaryDescription.h"

// FUNCTION: BFME2 0x002206F9 size=82 name=?rva002206F9@ArmySummaryDescription@@QAE_NPAVRva0037DCA5@@@Z evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
bool ArmySummaryDescription::rva002206F9(Rva0037DCA5 *unit)
{
	if (m_mode == 0)
	{
		unit->rva0037DF8D(&m_sink);
	}
	else
	{
		for (int i = 0; i < unit->m_templateCount; ++i)
		{
			m_sink.visit(unit->GetThingTemplate());
		}
	}
	return true;
}
