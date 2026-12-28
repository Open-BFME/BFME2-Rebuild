// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0023D0E3 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/GameLogic.h"
#include "Common/GlobalData.h"
#include "Common/MessageStream.h"
#include "GameNetwork/Network.h"
#include "GameNetwork/GameInfo.h"
#include "GameLogic/LinearCampaignManager.h"
#include "GameClient/LivingWorld.h"
#include "GameClient/InGameUI.h"

// FUNCTION: BFME2 0x0023D0E3 size=154 name=?DoExitMap@GameLogic@@QAEX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GameLogic::DoExitMap(Bool selfDestruct)
{
	if (selfDestruct && isInMultiplayerGame() && m_gameMode != 2 && TheGameInfo && !TheGameInfo->isSandbox())
	{
		GameMessage *selfDestructMsg = TheMessageStream->appendMessage(GameMessage::MSG_SELF_DESTRUCT);
		selfDestructMsg->appendBooleanArgument(true);
	}
	TheLinearCampaignManager->releaseCurrentCampaign();
	GameMessage *msg = TheMessageStream->appendMessage(GameMessage::MSG_CLEAR_GAME_DATA);
	if (TheLivingWorld)
		msg->appendIntegerArgument(2);
	if (!isInMultiplayerGame())
		rva0023CD9E(false, 0, true);
	TheInGameUI->m_8C5 = 1;
}
// FUNCTION: BFME2 0x0023D17D size=40 name=?rva0023D17D@GameLogic@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void GameLogic::rva0023D17D()
{
	for (Int i = 0; i < 8; ++i)
	{
		PlayerLeaveStatus &status = m_playerLeaveStatus[i];
		status.m_flag = true;
		status.m_unk4 = 0;
		status.m_unk8 = 0;
		status.m_unkC = 0;
		status.m_unk0 = 0;
		status.m_value = 255;
	}
}

// FUNCTION: BFME2 0x0023D1A5 size=62 name=?setPlayerLeaveStatus@GameLogic@@QAEXHABVAsciiString@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void GameLogic::setPlayerLeaveStatus(Int playerIndex, const AsciiString &name, Int value)
{
	if (playerIndex < 0 || playerIndex >= 8)
		return;
	m_playerLeaveStatus[playerIndex].m_flag = false;
	m_playerLeaveStatus[playerIndex].m_name = name;
	m_playerLeaveStatus[playerIndex].m_value = value;
}

// FUNCTION: BFME2 0x0023D1E3 size=30 name=?getPlayerLeaveStatus@GameLogic@@QAEPAUPlayerLeaveStatus@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
PlayerLeaveStatus *GameLogic::getPlayerLeaveStatus(Int playerIndex)
{
	if (playerIndex < 0 || playerIndex >= 8)
		return 0;
	return &m_playerLeaveStatus[playerIndex];
}

// FUNCTION: BFME2 0x0023D229 size=35 name=?Set@Rva0023D229@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void GameLogic::recordPlayerDefeatFrame(Int playerIndex)
{
	if (playerIndex < 0 || playerIndex >= 8)
		return;
	m_playerLeaveStatus[playerIndex].m_unk8 = TheGameLogic->getFrame();
}

// FUNCTION: BFME2 0x0023D24C size=35 name=?rva0023D24C@Rva0023D229@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void GameLogic::recordPlayerVictoryFrame(Int playerIndex)
{
	if (playerIndex < 0 || playerIndex >= 8)
		return;
	m_playerLeaveStatus[playerIndex].m_unkC = TheGameLogic->getFrame();
}

// FUNCTION: BFME2 0x0023D26F size=48 name=?rva0023D26F@GameLogic@@QAEX_N@Z evidence=S:strong (caller-this+position) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023D29F size=57 name=?sendEndSessionMsg@GameLogic@@QAEXXZ evidence=S:strong (caller-this+position+layout) tier=B hypothesis:mm1-gap-unit
void GameLogic::sendEndSessionMsg()
{
	if (!TheNetwork || TheNetwork->isPacketRouter())
	{
		GameMessage *msg = TheMessageStream->appendMessage(GameMessage::MSG_LW_DONE_SESSION);
		msg->appendIntegerArgument(m_unk0x38);
		m_unk0x3C = true;
	}
}
// FUNCTION: BFME2 0x0023D2D8 size=5 name=?clear@GameLogic@@QAEXXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
void GameLogic::clear()
{
	m_unk0x38 = 0;
}

// FUNCTION: BFME2 0x0023D2DD size=50 name=?rva0023D2DD@GameLogic@@QAEXXZ evidence=S:strong (caller-this+position+layout) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023D30F size=30 name=?rva0023D30F@GameLogic@@QAEXHHPAVUnicodeString@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void GameLogic::rva0023D30F(Int request, Int kind, UnicodeString *fileName)
{
	if (TheGameInfo != NULL && TheNetwork != NULL)
		TheNetwork->vslot108(request, kind, *fileName);
}

// FUNCTION: BFME2 0x0023D32D size=12 name=?Rva0023D32DGet@@YAEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023D339 size=34 name=?canPlayersTransferMoneyYet@@YA_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Bool canPlayersTransferMoneyYet()
{
	return TheGameLogic->getFrame() >= (UnsignedInt)(TheWritableGlobalData->m_numMinutesBeforePlayersCanTransferMoney * BfmeLogicFramesPerSecond * 60);
}

// FUNCTION: BFME2 0x0023D37F size=10 name=?rva0023D37F@Rva0023D37FFlags@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
