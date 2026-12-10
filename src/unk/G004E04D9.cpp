// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004E04D9 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameNetwork/DisconnectManager.h"
#include "GameLogic/LivingWorldBuilding.h"
#include "GameLogic/LivingWorldBuildingTemplate.h"

// FUNCTION: BFME2 0x004E04D9 size=36 name=?rva004E04D9@Rva004E04D9@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x004E0513 size=204 name=?rva004E0513@Rva004E0513@@QAEXPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x004E05DF size=10 name=?get@Rva004E05DFCmpBoolField@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x004E05E9 size=7 name=?rva004E05E9@DisconnectManager@@QBEHXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
Int DisconnectManager::rva004E05E9() const
{
	return m_unk0x264;
}

// FUNCTION: BFME2 0x004E05F0 size=21 name=?rva004E05F0@LivingWorldBuilding@@QAEPAVCreateAHeroData@@XZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x004E0605 size=7 name=?get@LivingWorldBuilding@@QBEEXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
UnsignedByte LivingWorldBuilding::get() const
{
	return m_buildingTemplate->getUnk0x08();
}
