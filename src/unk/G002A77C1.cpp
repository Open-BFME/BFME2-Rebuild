// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002A77C1 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/Command.h"
#include "Common/Xfer.h"

// FUNCTION: BFME2 0x002A77C1 size=87 name=?AddUpgradableCommandPointsToBonus@Command@@QAEXHW4ObjectID@@PBX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void Command::AddUpgradableCommandPointsToBonus(int points, ObjectID source, const void *filter)
{
	CommandPointsBonus bonus;
	bonus.m_source = source;
	bonus.m_points = points;
	bonus.m_filter = *static_cast<const ObjectFilter *>(filter);
	m_bonuses.push_back(bonus);
}

// FUNCTION: BFME2 0x002A7818 size=393 name=?rva002A7818@Command@@UAEXPAVXfer@@@Z evidence=X:proven (snapshot-name|vtable-slot) tier=B hypothesis:mm1-gap-unit
void Command::xfer(Xfer *xfer)
{
	Xfer::Version version(1, 7);
	*xfer == version;
	*xfer == m_commandPointsTotal;
	*xfer == m_pointsInUse;
	*xfer == m_playerIndex;
	if (version.m_minimum >= 2)
		*xfer == m_unk0x18;
	if (version.m_minimum >= 3)
		*xfer == m_unk0x1C;
	if (version.m_minimum >= 4)
		*xfer == m_commandPointBonus;
	if (version.m_minimum >= 5)
	{
		if (xfer->IsLoading())
		{
			m_bonuses.clear();
			Int count = 0;
			*xfer == count;
			for (Int i = 0; i < count; ++i)
			{
				CommandPointsBonus bonus;
				*xfer == bonus.m_points;
				XferObjectID(xfer, &bonus.m_source);
				bonus.m_filter.DoXfer(xfer);
				m_bonuses.push_back(bonus);
			}
		}
		else
		{
			Int count = m_bonuses.size();
			*xfer == count;
			for (_STL::vector<CommandPointsBonus>::iterator it = m_bonuses.begin(); it != m_bonuses.end(); ++it)
			{
				*xfer == it->m_points;
				XferObjectID(xfer, &it->m_source);
				it->m_filter.DoXfer(xfer);
			}
		}
	}
	if (version.m_minimum >= 6)
		*xfer == m_commandPointsMax;
	if (version.m_minimum >= 7)
		*xfer == m_unk0x2C;
}
