// cl: /O1
#include "GameNetwork/NetFileAnnounceCommandMsg.h"
#include "GameLogic/GameLogic.h"
#include "GameClient/EvaEvent.h"

extern Real MSEC_PER_CLIENTFRAME_REAL;
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G001DCCDE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x001DCCDE size=18 name=?isNonNegative@Rva001DCCDEFields@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool EvaEventStatus::isAboutToPlay() const
{
	return m_aboutToPlayTime >= 0.0f;
}
// FUNCTION: BFME2 0x001DCCF0 size=17 name=?isPositive@Rva001DCCF0Fields@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool EvaEventStatus::isBlocked() const
{
	return m_blockedTime > 0.0f;
}
// FUNCTION: BFME2 0x001DCD01 size=4 name=?get@Rva001DCD01ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
UnsignedByte NetFileAnnounceCommandMsg::getPlayerMask()
{
	return m_playerMask;
}
// FUNCTION: BFME2 0x001DCD05 size=23 name=?rva001DCD05@Rva001DCD05@@QAEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Coord3D *EvaEventStatus::getPosition()
{
	if (m_hasSecondPosition)
		return &m_secondPosition;
	return m_hasPosition ? &m_position : 0;
}
// FUNCTION: BFME2 0x001DCD1C size=32 name=?rva001DCD1C@GameLogic@@QAE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Bool GameLogic::rva001DCD1C()
{
	return m_gameMode == 8 || (m_gameMode == 9 && m_unk0x114 != 3);
}
// FUNCTION: BFME2 0x001DCD3C size=80 name=?rva001DCD3C@Rva001DCD3C@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void EvaEventStatus::clear()
{
	m_blockedTime = -1.0f;
	m_aboutToPlayTime = -1.0f;
	m_hasPosition = false;
	m_position.zero();
	m_hasSecondPosition = false;
	m_secondPosition.zero();
	m_hasPlayed = false;
	m_lastPlayedPosition.zero();
	m_lastReallyPlayedFrame = 0;
}
// FUNCTION: BFME2 0x001DCD8C size=35 name=?rva001DCD8C@EvaEventStatus@@QAEXXZ evidence=P:provisional (wb-assert) tier=B hypothesis:mm1-gap-unit
void EvaEventStatus::advanceTimers()
{
	m_blockedTime -= MSEC_PER_CLIENTFRAME_REAL;
	m_aboutToPlayTime -= MSEC_PER_CLIENTFRAME_REAL;
}
