// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0055ED5F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/Xfer.h"
#include "GameClient/FXParticleSystem.h"
#include "GameClient/FXParticleSystem/DefaultPhysicsModuleInfo.h"

// FUNCTION: BFME2 0x0055ED5F size=237 name=?writeINI@OutwardEmissionVelocityModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055EE5E size=109 name=??0DefaultPhysicsModuleInfo@FXParticleSystem@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055EECB size=110 name=?DoXfer@DefaultPhysicsModuleInfo@FXParticleSystem@@UAEXAAVXfer@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::DefaultPhysicsModuleInfo::DoXfer(Xfer &xfer)
{
	Xfer::Version version(1, 3);
	xfer == version;
	xfer == m_gravity;
	xfer == m_driftVelocity;
	xferRandomVariable(xfer, m_velocityDamping);
	if (version.m_minimum >= 2) {
		xfer == m_swirly;
	}
	if (version.m_minimum >= 3) {
		xfer == m_particlesAttachToBone;
	}
}
// FUNCTION: BFME2 0x0055EF6E size=87 name=?xfer@DefaultParticlePhysicsModuleInfo@@QAEXPAVXfer@@@Z evidence=S:strong (vtable-slot) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055EFC5 size=28 name=?rva0055EFC5@Rva0055EFC5@@UAEXPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055F000 size=407 name=?rva0055F000@Rva0055F218@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055F290 size=216 name=?Rva0055F290WriteHeader@@YAXPBXPAVFile@@PAI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055F4AE size=7 name=?get@Rva0055F4AEFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055F4B5 size=7 name=?get@W3DDisplay@@UBEMXZ evidence=X:proven (vtable) tier=B hypothesis:mm1-gap-unit
