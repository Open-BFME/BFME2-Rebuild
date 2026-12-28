// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00380200 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/SciencePurchasePointTracker.h"
#include "Common/Xfer.h"
#include "GameLogic/RankInfoStore.h"
#include "WWMath/FloatToLong.h"
#include <math.h>

extern RankInfoStore *TheRankInfoStore;

// FUNCTION: BFME2 0x00380200 size=13 name=?rva00380200@SciencePurchasePointTracker@@QAEPAVAsciiString@@XZ evidence=X:proven (wb-assert|wb-file) tier=B hypothesis:mm1-gap-unit
AsciiString *SciencePurchasePointTracker::getFactionName()
{
	if (m_source)
		return &m_source->m_factionName;
	return const_cast<AsciiString *>(&AsciiString::TheEmptyString);
}
// FUNCTION: BFME2 0x0038020D size=110 name=?rva0038020D@SciencePurchasePointTracker@@QAEXXZ evidence=X:proven (wb-assert|wb-file) tier=B hypothesis:mm1-gap-unit
void SciencePurchasePointTracker::refreshRankLimits()
{
	RankInfo *next = TheRankInfoStore ? TheRankInfoStore->getRankInfo(m_rankLevel + 1) : NULL;
	m_rankLevelLimit = next ? next->getFactionValue(*getFactionName()) : 0x7FFFFFFF;
	RankInfo *current = TheRankInfoStore ? TheRankInfoStore->getRankInfo(m_rankLevel) : NULL;
	m_unk0x24 = current ? current->getFactionValue(*getFactionName()) : 0;
}
// FUNCTION: BFME2 0x0038027B size=16 name=?rva0038027B@SciencePurchasePointTracker@@QAEXH@Z evidence=X:proven (wb-assert|wb-file) tier=B hypothesis:mm1-gap-unit
void SciencePurchasePointTracker::addSciencePurchasePoints(Int delta)
{
	m_sciencePurchasePoints += delta;
	if (m_sciencePurchasePoints < 0)
		m_sciencePurchasePoints = 0;
}
// FUNCTION: BFME2 0x0038028B size=84 name=?rva0038028B@SciencePurchasePointTracker@@QAEXXZ evidence=X:proven (wb-assert|wb-file) tier=B hypothesis:mm1-gap-unit
void SciencePurchasePointTracker::resetRank()
{
	m_unk0x28 = 0;
	m_rankLevel = 1;
	m_unk0x18 = 1;
	m_skillPoints = 0.0f;
	if (!m_source)
		m_sciencePurchasePoints = 0;
	else
		m_sciencePurchasePoints = m_source->m_intrinsicPoints;
	RankInfo *rank = TheRankInfoStore ? TheRankInfoStore->getRankInfo(1) : NULL;
	m_sciencePurchasePoints += rank ? rank->m_sciencePurchasePointsGranted : 0;
	refreshRankLimits();
}
// FUNCTION: BFME2 0x003802DF size=157 name=?getRankLevelLimit@SciencePurchasePointTracker@@QAEHXZ evidence=X:map request tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0038037C size=221 name=?rva0038037C@SciencePurchasePointTracker@@UAE_NH@Z evidence=X:proven (wb-assert|wb-file) tier=B hypothesis:mm1-gap-unit
Bool SciencePurchasePointTracker::setRankLevel(Int rankLevel)
{
	if (rankLevel < 1)
		rankLevel = 1;
	else if (rankLevel > TheRankInfoStore->getRankLevelCount())
		rankLevel = TheRankInfoStore->getRankLevelCount();

	Int limit = getRankLevelLimit();
	if (rankLevel > limit)
		rankLevel = limit;
	if (rankLevel == m_rankLevel)
		return false;
	if (rankLevel < m_rankLevel)
		resetRank();

	for (Int level = m_rankLevel + 1; level <= rankLevel; ++level)
	{
		RankInfo *rank = TheRankInfoStore->getRankInfo(level);
		if (!rank)
			continue;

		Int requiredPoints = rank->getFactionValue(*getFactionName());
		m_sciencePurchasePoints += rank->m_sciencePurchasePointsGranted;
		if (m_sciencePurchasePoints < 0)
			m_sciencePurchasePoints = 0;
		if (Float_To_Long(floor(m_skillPoints)) < requiredPoints)
			m_skillPoints = (Real)requiredPoints;
		grantRankBonuses(rank);
	}
	m_rankLevel = rankLevel;
	refreshRankLimits();
	return true;
}

// FUNCTION: BFME2 0x00380459 size=64 name=?rva00380459@SciencePurchasePointTracker@@QAEHH@Z evidence=X:proven (wb-assert|wb-file) tier=B hypothesis:mm1-gap-unit
Int SciencePurchasePointTracker::getRankLevelForSciencePoints(Int points)
{
	Int total = 0;
	for (Int rank = 1; rank < getRankLevelLimit(); ++rank)
	{
		total += TheRankInfoStore->getRankInfo(rank)->m_sciencePurchasePointsGranted;
		if (total >= points)
			return rank;
	}
	return 0;
}
// FUNCTION: BFME2 0x00380499 size=126 name=?rva00380499@SciencePurchasePointTracker@@QAEXPAVXfer@@@Z evidence=X:proven (wb-assert|wb-file) tier=B hypothesis:mm1-gap-unit
void SciencePurchasePointTracker::xfer(Xfer *xfer)
{
	Xfer::Version version(1, 2);
	*xfer == version;
	*xfer == m_skillPoints;
	*xfer == m_skillPointsModifier;
	*xfer == m_rankLevel;
	*xfer == m_unk0x18;
	*xfer == m_sciencePurchasePoints;
	if (version.m_minimum >= 2)
		*xfer == m_unk0x28;
	if (xfer->IsLoading())
		refreshRankLimits();
}
// FUNCTION: BFME2 0x00380517 size=12 name=?getValue@SciencePurchasePointTracker@@QAEMH@Z evidence=S:strong (position+fit) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003805BB size=281 name=?rva003805BB@SciencePurchasePointTracker@@QAE_NM_N@Z evidence=X:proven (wb-assert|wb-file) tier=B hypothesis:mm1-gap-unit
