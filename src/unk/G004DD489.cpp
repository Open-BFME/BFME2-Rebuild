// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004DD489 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/EmotionNugget.h"
#include "Common/Xfer.h"
// FUNCTION: BFME2 0x004DD489 size=400 name=?xfer@EmotionNugget@@QAEXPAVXfer@@@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
void EmotionNugget::xfer(Xfer *xfer)
{
	Xfer::Version version(1, 1);
	*xfer == version;
	XferObjectID(xfer, &m_id);
	*xfer == m_templateID;
	*xfer == m_nextFrame;

	Int count = m_targets.size();
	*xfer == count;
	if (xfer->IsLoading())
	{
		ObjectID id = (ObjectID)0;
		UnsignedInt frame = 0;
		for (Int i = 0; i < count; ++i)
		{
			XferObjectID(xfer, &id);
			*xfer == frame;
			m_targets[id] = frame;
		}
	}
	else
	{
		for (_STL::map<ObjectID, UnsignedInt>::iterator it = m_targets.begin(); it != m_targets.end(); ++it)
		{
			ObjectID id = it->first;
			UnsignedInt frame = it->second;
			XferObjectID(xfer, &id);
			*xfer == frame;
		}
	}

	count = m_templates.size();
	*xfer == count;
	if (xfer->IsLoading())
	{
		unsigned short key = 0;
		UnsignedInt value = 0;
		for (Int i = 0; i < count; ++i)
		{
			*xfer == key;
			*xfer == value;
			m_templates[key] = value;
		}
	}
	else
	{
		for (_STL::map<unsigned short, int>::iterator it = m_templates.begin(); it != m_templates.end(); ++it)
		{
			unsigned short key = it->first;
			UnsignedInt value = it->second;
			*xfer == key;
			*xfer == value;
		}
	}

	*xfer == m_untilFrame;
	*xfer == m_activatedFrame;
}
