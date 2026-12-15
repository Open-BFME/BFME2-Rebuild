// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0028A807 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/ThingTemplate.h"
#include "GameLogic/PathfinderPosGoalManager.h"

// FUNCTION: BFME2 0x0028A807 size=4 name=?inc@Rva0028A807DwordCounter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A80B size=4 name=?inc@Rva0028A80BDwordCounter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A80F size=4 name=?inc@Rva0028A80FDwordCounter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A813 size=5 name=?enable@Rva0028A813OneSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A818 size=18 name=?rva0028A818@@YAPAVXfer@@PAV1@PAVPathfinderPosGoalManager@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Xfer *rva0028A818(Xfer *xfer, PathfinderPosGoalManager *manager)
{
	manager->rva004DD658(xfer);
	return xfer;
}
// FUNCTION: BFME2 0x0028A82A size=24 name=?rva0028A82A@FiringTracker@@QBEPAXPAX@Z evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A842 size=9 name=?get@Rva0028A842CmpBoolField@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A84B size=23 name=?rva0028A84B@Rva0028A7B7@@QBEHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A862 size=9 name=?get@Rva0028A862CmpBoolField@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A86B size=8 name=?rva0028A86B@Rva0028A86B@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A873 size=8 name=?get@Rva0028A873WordField@@QBEGXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A87B size=8 name=?get@Rva0028A87BMovsxByteField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A883 size=8 name=?get@Rva0028A883MovsxByteField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A88B size=7 name=?get@Rva0028A88BFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A892 size=7 name=?get@Rva0028A892FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A899 size=7 name=?get@Rva0028A899FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A8A0 size=7 name=?get@Rva0028A8A0FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A8A7 size=7 name=?get@Rva0028A8A7FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A8AE size=7 name=?get@Rva0028A8AEFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A8B5 size=45 name=?clampVisionBonusPercent@ThingTemplate@@QBEXPAM@Z evidence=X:map request tier=B hypothesis:mm1-gap-unit
void ThingTemplate::clampVisionBonusPercent(Real *value) const
{
	if (*value > m_maxVisionBonusPercent)
		*value = m_maxVisionBonusPercent;
	if (*value < m_minVisionBonusPercent)
		*value = m_minVisionBonusPercent;
}

// FUNCTION: BFME2 0x0028A8E2 size=7 name=?get@Rva0028A8E2FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A8E9 size=7 name=?get@Rva0028A8E9DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A8F0 size=7 name=?get@Rva0028A8F0DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A8F7 size=7 name=?get@Rva0028A8F7LeaGetter@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A8FE size=7 name=?get@Rva0028A8FEFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A905 size=7 name=?get@Rva0028A905FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A90C size=7 name=?get@Rva0028A90CFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A913 size=7 name=?get@Rva0028A913FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A91A size=7 name=?get@Rva0028A91AFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A921 size=7 name=?get@Rva0028A921DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A928 size=7 name=?get@Rva0028A928DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A92F size=7 name=?get@Rva0028A92FDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A936 size=7 name=?get@PeerDefs@@QBEHXZ evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A93D size=7 name=?get@Rva0028A93DLeaGetter@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A944 size=7 name=?get@Rva0028A944DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A94B size=7 name=?get@Rva0028A94BDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A952 size=8 name=?get@Rva0028A952WordIntField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A95A size=7 name=?get@Rva0028A95AFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A961 size=7 name=?get@Rva0028A961ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A968 size=7 name=?get@Rva0028A968ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A96F size=7 name=?get@Rva0028A96FByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A976 size=7 name=?get@Rva0028A976ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A97D size=7 name=?get@Rva0028A97DByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A984 size=7 name=?get@Rva0028A984DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A98B size=7 name=?get@Rva0028A98BDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A992 size=7 name=?get@Rva0028A992FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A999 size=7 name=?get@Rva0028A999DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A9A0 size=7 name=?get@Rva0028A9A0DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A9A7 size=7 name=?get@Rva0028A9A7ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A9AE size=7 name=?get@Rva0028A9AEFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A9B5 size=10 name=?get@Rva0028A9B5ScaledIntField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A9BF size=10 name=?get@Rva0028A9BFScaledIntField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A9C9 size=10 name=?get@Rva0028A9C9ScaledIntField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A9D3 size=7 name=?get@Rva0028A9D3LeaGetter@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028A9FE size=13 name=?set@Rva0028A9FEByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA0B size=10 name=?setValue@Rva0028AA0BOpaqueOwner@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA15 size=7 name=?get@Rva0028AA15ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA1C size=5 name=?enable@Rva0028AA1COneSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA21 size=10 name=?get@Rva0028AA21ByteChase32Field@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA2B size=7 name=?get@Rva0028AA2BByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA32 size=7 name=?get@Rva0028AA32ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA39 size=7 name=?get@Rva0028AA39ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA40 size=7 name=?get@Rva0028AA40DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA47 size=7 name=?get@Rva0028AA47ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA4E size=7 name=?get@Rva0028AA4EByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA55 size=24 name=?bfmeGoBLA@BfmeThingBLA@@QAEXPAX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA6D size=10 name=?get@Rva0028AA6DPtrChase32Field@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0028AA77 size=10 name=?get@Rva0028AA77ByteChase32Field@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
