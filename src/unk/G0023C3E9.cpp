// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// platformsdk
#include <windows.h>
#include "Common/ThingFactory.h"
#include "GameClient/GameWindow.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/LivingWorldLogic.h"
#include "GameLogic/Object.h"
#include "GameClient/LoadScreen.h"
#include "Common/Recorder.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0023C3E9 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/AptSaveLoad.h"
extern HWND ApplicationHWnd;
// FUNCTION: BFME2 0x0023C3E9 size=17 name=?set@Rva003826C0@@QAEXHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C3FA size=10 name=?set@Rva0023C3FAFlag@@QAEX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C404 size=13 name=?set@Rva0023C404ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C411 size=7 name=?get@Rva0023C411ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C418 size=4 name=?get@Rva0023C418ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C41C size=4 name=?rva0023C41C@Rva0023C41C@@QAEPAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C420 size=20 name=?rva0023C420@Rva0023C420@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C434 size=7 name=?getNextObject@Object@@QAEPAV1@XZ evidence=X:map request tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
// Typed on the first base class so the member pointer is one word and needs no dynamic initializer.
Object *(Thing::*ObjectGetNextObject)(void) = static_cast<Object *(Thing::*)(void)>(&Object::getNextObject);
// FUNCTION: BFME2 0x0023C43B size=13 name=?set@Rva0023C43BDwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C448 size=7 name=?get@Rva0023C448LeaGetter@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C44F size=7 name=?get@Rva0023C44FDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C456 size=13 name=?set@Rva0023C456ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C463 size=13 name=?set@Rva0023C463DwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C470 size=15 name=?rva0023C470@Rva0023C470@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C47F size=9 name=?rva0023C47F@Rva0023C470@@QBEIXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C488 size=8 name=?disable@Rva0023C488ByteZeroSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C490 size=7 name=?get@Rva0023C490DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C497 size=10 name=?setForceBusyState@SupplyTruckAIUpdate@@UAEX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C4A1 size=12 name=?rva0023C4A1@Rva0023C4A1@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C4B9 size=7 name=?get@Rva0023C4B9DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C4C0 size=7 name=?get@Rva0023C4C0DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C4C7 size=7 name=?get@Rva0023C4C7DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C4CE size=13 name=?setFlags@Rva0023C4CEFields@@QAEXI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C4DB size=8 name=?Rva0023C4DBSet@@YAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0023C4DBSet()
{
	isLoadingMap = 1;
}
// FUNCTION: BFME2 0x0023C4E3 size=8 name=?Rva0023C4E3Clear@@YAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0023C4E3Clear()
{
	isLoadingMap = 0;
}
// FUNCTION: BFME2 0x0023C4EB size=13 name=?winSetLayout@GameWindow@@QAEXPAVWindowLayout@@@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
void GameWindow::winSetLayout(WindowLayout *layout)
{
	m_layout = layout;
}
// FUNCTION: BFME2 0x0023C4F8 size=14 name=?get@Rva0023C4F8BothFlags@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C506 size=13 name=?set@Rva0023C506ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C51A size=8 name=?get@Rva0023C51AMovsxByteField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C522 size=7 name=?get@Rva0023C522FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C529 size=7 name=?get@Rva0023C529ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C530 size=7 name=?get@Rva0023C530FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C537 size=7 name=?get@Rva0023C537FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C53E size=7 name=?get@Rva0023C53EByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C545 size=7 name=?get@Rva0023C545ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C54C size=6 name=?Rva0023C54CGet@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int Rva0023C54CGet()
{
	return (int)AptSaveLoad::s_instance;
}
// FUNCTION: BFME2 0x0023C552 size=15 name=?rva0023C552@@YAXABVUnicodeString@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C561 size=4 name=?get@Rva0023C561ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C5C4 size=12 name=?get@Rva0023C5C4CmpBoolField@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C607 size=7 name=?get@Rva0023C607ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C629 size=24 name=?release@Rva00382AA0@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C641 size=37 name=?rva0023C641@Rva0023C641@@QAEXPBD@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C666 size=62 name=?rva0023C666@GameLogic@@QAE_NXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
Bool GameLogic::rva0023C666()
{
	return m_gameMode == 0 || m_gameMode == 6 ||
		(TheRecorder && TheRecorder->getMode() == RECORDERMODETYPE_PLAYBACK &&
			(TheRecorder->m_originalGameMode == 0 || TheRecorder->m_originalGameMode == 6));
}

// FUNCTION: BFME2 0x0023C6A4 size=33 name=?rva0023C6A4@GameLogic@@QAE_NXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
Bool GameLogic::rva0023C6A4()
{
	if (m_unk0x114 == 3 && TheLivingWorldLogic && TheLivingWorldLogic->m_flagB4)
		return true;
	return false;
}

// FUNCTION: BFME2 0x0023C6C5 size=56 name=?rva0023C6C5@GameLogic@@QAEDXZ evidence=S:strong (caller-this+own-this-calls) tier=B hypothesis:mm1-gap-unit
char GameLogic::rva0023C6C5()
{
	if (isInMultiplayerGame())
		return true;
	if (TheRecorder && TheRecorder->getMode() == RECORDERMODETYPE_PLAYBACK &&
		(TheRecorder->m_originalGameMode == 1 || TheRecorder->m_originalGameMode == 5))
		return true;
	return false;
}

// FUNCTION: BFME2 0x0023C748 size=97 name=?rva0023C748@GameLogic@@QAEDXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
char GameLogic::rva0023C748()
{
	if (!TheLivingWorldLogic || !TheLivingWorldLogic->isSelectionLocked())
	{
		if (m_gameMode == 5)
			return true;
		if (m_gameMode == 1)
			return true;
		if (m_gameMode == 2)
			return true;
		if (TheRecorder && TheRecorder->getMode() == RECORDERMODETYPE_PLAYBACK &&
			(TheRecorder->m_originalGameMode == 2 || TheRecorder->m_originalGameMode == 1 || TheRecorder->m_originalGameMode == 5))
			return true;
	}
	return false;
}

// FUNCTION: BFME2 0x0023C7A9 size=7 name=?rva0023C7A9@GameLogic@@QBEHXZ evidence=S:strong (position+fit) tier=B hypothesis:mm1-gap-unit
Int GameLogic::rva0023C7A9() const
{
	return m_unk0x154;
}

// FUNCTION: BFME2 0x0023C7B0 size=11 name=?apply@GameLogic@@QAEXXZ evidence=S:strong (position+fit) tier=B hypothesis:mm1-gap-unit
void GameLogic::apply()
{
	m_unk0x90 = 7;
}

// FUNCTION: BFME2 0x0023C7BB size=23 name=?rva0023C7BB@GameLogic@@QAEXH@Z evidence=X:proven (caller-this) tier=B hypothesis:mm1-gap-unit
void GameLogic::updateLoadProgress(Int progress)
{
	if (m_loadScreen)
		m_loadScreen->update(progress);
}

// FUNCTION: BFME2 0x0023C7D2 size=35 name=?rva0023C7D2@GameLogic@@QAEXXZ evidence=X:proven (caller-this) tier=B hypothesis:mm1-gap-unit
void GameLogic::deleteLoadScreen()
{
	if (m_loadScreen)
	{
		::delete m_loadScreen;
		m_loadScreen = NULL;
	}
}

// FUNCTION: BFME2 0x0023C83B size=35 name=?rva0023C83B@Rva0023C83B@@QAEPAV1@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0023C85E size=29 name=?Rva0023C85EDisable@@YAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0023C85EDisable()
{
	HMENU menu = GetSystemMenu(ApplicationHWnd, FALSE);
	EnableMenuItem(menu, SC_CLOSE, MF_BYCOMMAND);
}
// FUNCTION: BFME2 0x0023C87B size=95 name=?rva0023C87B@Rva0023C87BLogic@@QAEPAVGameInfo@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
