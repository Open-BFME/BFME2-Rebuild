// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0055D976 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WWMath/Matrix3D.h"
#include "GameClient/FXParticleSystem/OrthoEmissionVelocity.h"
#include "GameClient/FXParticleSystem/OrthoEmissionVelocityModule.h"
#include "GameClient/FXParticleSystem/SphericalEmissionVelocity.h"
#include "GameClient/FXParticleSystem/CylindricalEmissionVelocity.h"
#include "Common/Xfer.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"

// FUNCTION: BFME2 0x0055D976 size=18 name=?parse@LightningEmissionModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055D988 size=29 name=?getValue@Rva0055D988@@QBE?AURva0055D988Value@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055DB41 size=146 name=?DoXfer@Rva0055DB41@@UAEXAAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055DBD3 size=232 name=?rva0055DBD3@LightningEmissionModule@FXParticleSystem@@QAEXPAVCoord3D@@PBXMM@Z evidence=X:proven (vtable) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055DCBB size=251 name=?Inverse_Transform_Vector@Matrix3D@@SAXABV1@ABVVector3@@PAV2@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void Matrix3D::Inverse_Transform_Vector(const Matrix3D &tm, const Vector3 &in, Vector3 *out)
{
	Vector3 tmp;
	const Vector3 *v;
	if (out == &in) {
		tmp = in;
		v = &tmp;
	} else {
		v = &in;
	}
	Vector3 diff(v->X - tm[0][3], v->Y - tm[1][3], v->Z - tm[2][3]);
	Vector3 tmp2;
	const Vector3 *d;
	if (out == &diff) {
		tmp2 = diff;
		d = &tmp2;
	} else {
		d = &diff;
	}
	out->X = tm[0][0] * d->X + tm[1][0] * d->Y + tm[2][0] * d->Z;
	out->Y = tm[0][1] * d->X + tm[1][1] * d->Y + tm[2][1] * d->Z;
	out->Z = tm[0][2] * d->X + tm[1][2] * d->Y + tm[2][2] * d->Z;
}
// FUNCTION: BFME2 0x0055DDB6 size=27 name=?get@Rva0055DDB6SmartField@@QBE?AVRvaSmartPtr12@@XZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055DDD1 size=1295 name=?getPosition@LightningEmissionModule@FXParticleSystem@@UAE?AVCoord3D@@MMHH@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055E39E size=582 name=?writeINI@LightningEmissionModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055E5E4 size=18 name=?parse@TerrainFireEmissionModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055E5F6 size=64 name=?xfer@Rva003AF9A9@@MAEXPAVXfer@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055E636 size=97 name=?Rva0055E636Compute@@YGXPAVCoord3D@@0MM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055E697 size=61 name=?rva0055E697@Rva0055E697@@QAEXHHHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055E6D4 size=313 name=?writeINI@TerrainFireEmissionModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055E80D size=18 name=?parse@OrthoEmissionVelocityModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::OrthoEmissionVelocityModuleTemplate::parse(INI *ini)
{
	static const FieldParse dataFieldParse[] =
	{
		{ "X", INI::parseGameClientRandomVariable, 0, offsetof(OrthoEmissionVelocityModuleTemplate, m_x) },
		{ "Y", INI::parseGameClientRandomVariable, 0, offsetof(OrthoEmissionVelocityModuleTemplate, m_y) },
		{ "Z", INI::parseGameClientRandomVariable, 0, offsetof(OrthoEmissionVelocityModuleTemplate, m_z) },
		{ 0, 0, 0, 0 }
	};

	ini->initFromINI(this, dataFieldParse);
}

// FUNCTION: BFME2 0x0055E81F size=61 name=?getVelocity@OrthoEmissionVelocityModule@FXParticleSystem@@UAE?AUCoord3D@2@HH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
FXParticleSystem::Coord3D FXParticleSystem::OrthoEmissionVelocityModule::getVelocity(int, int)
{
	float values[3];
	values[0] = m_x.getValue();
	values[1] = m_y.getValue();
	values[2] = m_z.getValue();
	Coord3D velocity;
	velocity.x = values[0];
	velocity.y = values[1];
	velocity.z = values[2];
	return velocity;
}

// FUNCTION: BFME2 0x0055E85C size=53 name=?xfer@OrthoEmissionVelocityModule@FXParticleSystem@@MAEXPAVXfer@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::OrthoEmissionVelocityModule::xfer(Xfer *xfer)
{
	xfer->Version1();
	xferRandomVariable(*xfer, m_x);
	xferRandomVariable(*xfer, m_y);
	xferRandomVariable(*xfer, m_z);
}

// FUNCTION: BFME2 0x0055E891 size=216 name=?Rva0055E891WriteVelocityHeader@@YAXPBXPAVFile@@PAI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055E969 size=275 name=?writeINI@OrthoEmissionVelocityModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055EA7C size=18 name=?parse@SphericalEmissionVelocityModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::SphericalEmissionVelocityModuleTemplate::parse(INI *ini)
{
	static const FieldParse dataFieldParse[] =
	{
		{ "Speed", INI::parseGameClientRandomVariable, 0, offsetof(SphericalEmissionVelocityModuleTemplate, m_speed) },
		{ 0, 0, 0, 0 }
	};

	ini->initFromINI(this, dataFieldParse);
}
// FUNCTION: BFME2 0x0055EAAD size=197 name=?writeINI@SphericalEmissionVelocityModuleTemplate@FXParticleSystem@@UBEXAAVFile@@I@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0055EB72 size=18 name=?parse@CylindricalEmissionVelocityModuleTemplate@FXParticleSystem@@QAEXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void FXParticleSystem::CylindricalEmissionVelocityModuleTemplate::parse(INI *ini)
{
	static const FieldParse dataFieldParse[] =
	{
		{ "Radial", INI::parseGameClientRandomVariable, 0, offsetof(CylindricalEmissionVelocityModuleTemplate, m_radial) },
		{ "Normal", INI::parseGameClientRandomVariable, 0, offsetof(CylindricalEmissionVelocityModuleTemplate, m_normal) },
		{ 0, 0, 0, 0 }
	};

	ini->initFromINI(this, dataFieldParse);
}
