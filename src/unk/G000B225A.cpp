// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000B225A name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "WW3D2/Shadow.h"
#include "WWMath/Matrix3D.h"

// Two of the shadow style bits RadiusDecal parses by name.
static const Int SHADOW_ALPHA_DECAL_DYNAMIC = 1 << 10;
static const Int SHADOW_ADDITIVE_DECAL_DYNAMIC = 1 << 11;

// FUNCTION: BFME2 0x000B225A size=4 name=?get@AIAttackMeleeEngageState@@QBEEXZ evidence=S:strong (vtable-slot) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B225E size=7 name=?get@Rva000B225EDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2265 size=7 name=?get@Rva000B2265DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B226C size=7 name=?get@Rva000B226CDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2273 size=19 name=?rva000B2273@Rva000B2273@@QBE_NE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2286 size=7 name=?get@Rva000B2286FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B228D size=7 name=?get@Rva000B228DFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2294 size=7 name=?get@Rva000B2294ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B229B size=7 name=?get@Rva000B229BByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B22A2 size=7 name=?get@Rva000B22A2ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B22A9 size=10 name=?rva000B22A9@Rva000B22A9@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B22B3 size=24 name=?rva000B22B3@Shadow@@QBEHXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
Int Shadow::rva000B22B3() const
{
	if (m_type == SHADOW_ALPHA_DECAL_DYNAMIC || m_type == SHADOW_ADDITIVE_DECAL_DYNAMIC)
		return 1;
	return 0;
}
// FUNCTION: BFME2 0x000B22CB size=25 name=?setSize@Shadow@@QAEXMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void Shadow::setSize(Real width, Real height)
{
	m_width = width;
	m_height = height;
}

// FUNCTION: BFME2 0x000B22E4 size=15 name=?rva000B22E4@Rva000B22E4NullForwarder@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B22F3 size=21 name=?rva000B22F3@Rva000B22F3@@QAEXM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2308 size=33 name=?rva000B2308@Rva000B1984@@QAEPAV1@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2329 size=18 name=?rva000B2329@Rva000B1984@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B233B size=6 name=?rva000B233B@Rva000B1984@@QBEIXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2341 size=8 name=?rva000B2341@Rva000B1984@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2349 size=24 name=?rva000B2349@Rva000B1984@@QAEX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2361 size=31 name=?rva000B2361@Rva000B2361@@QAEPAHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2380 size=11 name=?get@Rva000B2380CmpBoolField@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B238B size=7 name=?get@Rva000B238BByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2392 size=13 name=?set@Rva000B2392ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B239F size=24 name=?set@Rva0075AF60PairAssign@@QAEXABUPairRva0075AF60PairAssign@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B23B7 size=7 name=?get@Rva000B23B7DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B23BE size=26 name=?clamp779@@YAHHHH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
int clamp779(int value, int minimum, int maximum)
{
	if (value < minimum)
		return minimum;
	if (value > maximum)
		return maximum;
	return value;
}
// FUNCTION: BFME2 0x000B23E2 size=51 name=?Adjust_Translation@Matrix3D@@QAEXABVVector3@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void Matrix3D::Adjust_Translation(const Vector3 &t)
{
	Row[0][3] += t[0];
	Row[1][3] += t[1];
	Row[2][3] += t[2];
}

// FUNCTION: BFME2 0x000B2415 size=65 name=?Translate_X@Matrix3D@@QAEXM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void Matrix3D::Translate_X(float x)
{
	Row[0][3] += Row[0][0] * x;
	Row[1][3] += Row[1][0] * x;
	Row[2][3] += Row[2][0] * x;
}

// FUNCTION: BFME2 0x000B2456 size=66 name=?Translate_Z@Matrix3D@@QAEXM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void Matrix3D::Translate_Z(float z)
{
	Row[0][3] += Row[0][2] * z;
	Row[1][3] += Row[1][2] * z;
	Row[2][3] += Row[2][2] * z;
}

// FUNCTION: BFME2 0x000B2498 size=204 name=?Rotate_X@Matrix3D@@QAEXM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2564 size=252 name=?Pre_Rotate_Z@Matrix3D@@QAEXM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2660 size=29 name=?submul@@YAMABVVector4@@MMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B267D size=552 name=?mul@Matrix3D@@QAEXABV1@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B28A5 size=26 name=?set@Rva001BDA20@@QAEXABVRva0036CA00Str@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B28C8 size=7 name=?get@Rva000B28C8AddDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B28CF size=7 name=?get@Rva000B28CFFloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B28D6 size=7 name=?get@Rva000B28D6ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B28DD size=7 name=?get@Rva000B28DDByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B28E4 size=7 name=?get@Rva000B28E4ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B28EB size=7 name=?get@Rva000B28EBByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B28F2 size=7 name=?get@Rva000B28F2LeaGetter@@QBEPAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B28F9 size=13 name=?set@Rva000B28F9ByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2906 size=7 name=?get@Rva000B2906DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B290D size=13 name=?set@Rva000B290DByteSlot@@QAEXE@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B291A size=7 name=?get@Rva000B291AByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2921 size=16 name=?Rva0075B180StatusMask@@YA_NI@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool Rva0075B180StatusMask(unsigned int flags)
{
	return (flags & 0x1d0) != 0;
}
// FUNCTION: BFME2 0x000B2931 size=20 name=?rva0075b1a0@@YAHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int rva0075b1a0(int a, int b)
{
	return (a & b & 0x1d0) != 0;
}
// FUNCTION: BFME2 0x000B2945 size=27 name=?clear@TurretInfo@ModelConditionInfo@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B2960 size=82 name=?clear@WeaponBarrelInfo@ModelConditionInfo@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B29B2 size=17 name=?rva000B29B2@Rva000B29B2@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B29C3 size=6 name=?Rva000B29C3Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x000B29C9 size=10 name=?Rva000B29C9Set@@YAXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
