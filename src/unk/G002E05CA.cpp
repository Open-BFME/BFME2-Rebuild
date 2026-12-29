// cl: /O1
#include "Common/Xfer.h"
#include "GameLogic/LivingWorldPlayer.h"
#include "GameLogic/LivingWorldLogic.h"
#include "GameNetwork/GameInfo.h"

extern LivingWorldLogic *TheLivingWorldLogic;
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002E05CA name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x002E05CA size=24 name=?XferLivingWorldRegionBonusRuleID@@YAXPAVXfer@@PAH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void XferLivingWorldRegionBonusRuleID(Xfer *xfer, int *value)
{
	xfer->XferEnum("LivingWorldRegionBonusRuleID", value, 4);
}
// FUNCTION: BFME2 0x002E05E2 size=12 name=?get@Rva002E05E2CmpBoolField@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E05EE size=7 name=?get@Rva002E05EELeaGetter@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E05F5 size=7 name=?get@Rva0002E05F5PtrChaseField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E05FC size=7 name=?get@Rva0002E05FCPtrChaseField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E0603 size=7 name=?get@Rva002E0603DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E060A size=19 name=?rva002E060A@Rva002E060A@@QBE?AVCoord3D@@XZ evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E061D size=11 name=?rva002E061D@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E0628 size=6 name=?getFieldParse@Rva002E0628Table@@SAPBUFieldParse@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E062E size=13 name=?set@Rva002E062EDwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E063B size=13 name=?get@Rva002E063B@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E0648 size=32 name=?rva002E0648@Rva002E0648Owner@@QAEXPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E0668 size=5 name=?clear@Rva002E0668DwordClearer@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E066D size=8 name=?apply@@YAXXZ evidence=S:strong (no-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E0675 size=8 name=?apply@Rva002E0675DwordImmSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E067D size=10 name=?set@Rva002E067DDwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E0687 size=18 name=?rva002E0687@LivingWorldPlayer@@QBE_NXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
bool LivingWorldPlayer::rva002E0687() const
{
	return TheLivingWorldLogic->m_localPlayer == this;
}
// FUNCTION: BFME2 0x002E0699 size=31 name=?GetConflictResolveType@LivingWorldPlayer@@QAEHXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E06B8 size=55 name=?rva002E06B8@LivingWorldPlayer@@QAEPAVGameSlot@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
GameSlot *LivingWorldPlayer::rva002E06B8()
{
	GameInfo *game = TheGameInfo;
	if (!game)
		return NULL;

	for (int i = 0; i < MAX_SLOTS; ++i)
	{
		GameSlot *slot = game->getSlot(i);
		if (slot->m_state != SLOT_CLOSED && slot->m_livingWorldPlayerID == m_id)
			return slot;
	}
	return NULL;
}

// FUNCTION: BFME2 0x002E06EF size=23 name=?rva002E06EF@LivingWorldPlayer@@QAEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E0706 size=24 name=??RRva002E0864Cmp@@QBE_NPAX0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x002E071E size=48 name=?rva002E071E@LivingWorldPlayer@@QBE_NPBV1@@Z evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
bool LivingWorldPlayer::rva002E071E(const LivingWorldPlayer *other) const
{
	if (other->m_id == m_id)
		return true;
	if (m_team == -1 || other->m_team == -1)
		return false;
	return m_team == other->m_team;
}
