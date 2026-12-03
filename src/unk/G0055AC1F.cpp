// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0055AC1F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/ScoredKillTracker.h"
// FUNCTION: BFME2 0x0055AC1F size=88 name=??4ScoredKillTracker@@QAEAAV0@ABV0@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
ScoredKillTracker &ScoredKillTracker::operator=(const ScoredKillTracker &other)
{
	if (this != &other)
	{
		rva0055A91A();
		m_trackingDuration = other.m_trackingDuration;
		m_filter = other.m_filter;
		m_playerMask = other.m_playerMask;
		m_killFrames = other.m_killFrames;
		m_killCount = other.m_killCount;
		m_lastKillPosition = other.m_lastKillPosition;
		if (other.m_scoreKeeper != NULL)
			hookToKeeper(other.m_scoreKeeper);
	}
	return *this;
}
