// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O001A0F80 name-evidence=Z
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WW3D2/ParticleEmitterDefClass.h"
#include "WWMath/v3_rnd.h"

// FUNCTION: BFME2 0x001A0F80 size=41 name=?Get_Velocity@ParticleEmitterDefClass@@QBE?AVVector3@@XZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x001A0FB0 size=41 name=?Get_Acceleration@ParticleEmitterDefClass@@QBE?AVVector3@@XZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x001A0FE0 size=7 name=?get@Rva001A0FE0DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x001A0FF0 size=7 name=?Get_Outward_Vel@ParticleEmitterDefClass@@QBEMXZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
float ParticleEmitterDefClass::Get_Outward_Vel() const
{
	return m_InfoV2.OutwardVel;
}

// FUNCTION: BFME2 0x001A1000 size=7 name=?Get_Vel_Inherit@ParticleEmitterDefClass@@QBEMXZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
float ParticleEmitterDefClass::Get_Vel_Inherit() const
{
	return m_InfoV2.VelInherit;
}

// FUNCTION: BFME2 0x001A1010 size=7 name=?Get_Future_Start_Time@ParticleEmitterDefClass@@QBEMXZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
float ParticleEmitterDefClass::Get_Future_Start_Time() const
{
	return m_ExtraInfo.FutureStartTime;
}

// FUNCTION: BFME2 0x001A1020 size=23 name=?Get_Shader@ParticleEmitterDefClass@@QBEXAAVShaderClass@@@Z evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
// FUNCTION: BFME2 0x001A1040 size=11 name=?Get_Creation_Volume@ParticleEmitterDefClass@@QBEPAVVector3Randomizer@@XZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
Vector3Randomizer *ParticleEmitterDefClass::Get_Creation_Volume() const
{
	return m_pCreationVolume->Clone();
}
// FUNCTION: BFME2 0x001A1050 size=11 name=?Get_Velocity_Random@ParticleEmitterDefClass@@QBEPAVVector3Randomizer@@XZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
Vector3Randomizer *ParticleEmitterDefClass::Get_Velocity_Random() const
{
	return m_pVelocityRandomizer->Clone();
}

// FUNCTION: BFME2 0x001A1060 size=7 name=?Get_Line_Properties@ParticleEmitterDefClass@@QBEPBUW3dEmitterLinePropertiesStruct@@XZ evidence=N:ledger tier=B hypothesis:mm1-fragment-path-elsewhere
const W3dEmitterLinePropertiesStruct *ParticleEmitterDefClass::Get_Line_Properties() const
{
	return &m_LineProperties;
}
