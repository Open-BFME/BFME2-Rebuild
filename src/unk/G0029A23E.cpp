#include "GameClient/GameWindow.h"
#include "GameClient/InGameUI.h"
#include "GameLogic/GameLogic.h"
extern bool BfmeFormationPreviewUseDecals;
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0029A23E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0029A23E size=17 name=?set@Rva00299790BlockAssign@@QAEXABUBlockRva00299790BlockAssign@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A24F size=6 name=?getFormationPreviewUseDecals@@YA_NXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
bool getFormationPreviewUseDecals()
{
	return BfmeFormationPreviewUseDecals;
}

// FUNCTION: BFME2 0x0029A255 size=8 name=?rva0029A255@Rva0029A255Float@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A25D size=11 name=?getValue@Rva0029A25DArray@@QAEHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A268 size=7 name=?get@Rva0029A268ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A26F size=6 name=?Rva0029A26FGet@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A275 size=18 name=?set@Rva0043A630PairAssign@@QAEXABUPairRva0043A630PairAssign@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A290 size=13 name=?set@Rva0029A290ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A29D size=13 name=?set@Rva0029A29DByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A2AA size=13 name=?set@Rva0029A2AAByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A2B7 size=13 name=?set@Rva0029A2B7ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A2C4 size=13 name=?set@Rva0029A2C4DwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A2D1 size=13 name=?set@Rva0029A2D1ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A2DE size=13 name=?set@Rva0029A2DEByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A2EB size=13 name=?set@Rva0029A2EBByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A2F8 size=13 name=?set@Rva0029A2F8ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A305 size=13 name=?set@Rva0029A305ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A312 size=13 name=?set@Rva0029A312ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A31F size=13 name=?set@Rva0029A31FByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A32C size=13 name=?set@Rva0029A32CByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A339 size=7 name=?inc@Rva0029A339DwordCounter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A340 size=7 name=?dec@Rva0029A340DwordCounter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A347 size=13 name=?rva0029A347@Rva0029A347@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A354 size=14 name=?rva0029A354@Rva0029A347@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A378 size=12 name=?get@Rva0029A378CmpBoolField@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A389 size=19 name=?Rva0029A389@@YAIII@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
UnsignedInt Rva0029A389(UnsignedInt hash, UnsignedInt value)
{
	return ((value >> 27) ^ (value << 5)) ^ hash;
}
// FUNCTION: BFME2 0x0029A39C size=32 name=?showReplayControls@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void showReplayControls()
{
	if (m_replayWindow)
	{
		Bool show = TheGameLogic->getGameMode() == 3;	// the replay game mode
		m_replayWindow->winHide(!show);
	}
}

// FUNCTION: BFME2 0x0029A3BC size=18 name=?hideReplayControls@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void hideReplayControls()
{
	if (m_replayWindow)
		m_replayWindow->winHide(TRUE);
}

// FUNCTION: BFME2 0x0029A3CE size=57 name=?toggleReplayControls@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void toggleReplayControls()
{
	if (m_replayWindow)
	{
		Bool show = TheGameLogic->getGameMode() == 3 && m_replayWindow->winIsHidden();
		m_replayWindow->winHide(!show);
	}
}

// FUNCTION: BFME2 0x0029A407 size=19 name=?rva0029A407@Rva0029A407@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A41A size=28 name=?rva0029A41A@Rva0029A41A@@QAEXPAURGBColor@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A436 size=28 name=?setAngle@Rva0029A436@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A452 size=23 name=?setPosition@Rva0029A436@@QAEXPBVCoord3D@@@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A469 size=33 name=?rva0029A469@Rva0029A469@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A48A size=30 name=?rva0029A48A@Rva0029A48A@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A4A8 size=17 name=?rva0029A4A8@Rva0029A48A@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0029A4B9 size=17 name=?rva0029A4B9@Rva0029A48A@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
