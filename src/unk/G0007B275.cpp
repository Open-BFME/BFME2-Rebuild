// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
#include "WWMath/Rva0007B342.h"
#include "WWMath/Rva0007B459MatrixArrayTransform.h"
// object=G0007B275 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0007B275 size=10 name=?rva0007B275@Rva0007B275@@SAX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007B29D size=15 name=?Fast_Is_Float_Positive@WWMath@@SA_NABM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
bool (*WWMathFastIsFloatPositive)(const float &) = &WWMath::Fast_Is_Float_Positive;
// FUNCTION: BFME2 0x0007B2AC size=49 name=??K@YA?AVVector2@@ABV0@M@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007B2DD size=40 name=??H@YA?AVVector2@@ABV0@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
Vector2 (*Vector2AddEntry)(const Vector2 &, const Vector2 &) = &operator+;
// FUNCTION: BFME2 0x0007B305 size=40 name=??G@YA?AVVector2@@ABV0@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007B32D size=21 name=?Perp_Dot_Product@Vector2@@SAMABV1@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
Real (*Vector2PerpDotProduct)(const Vector2 &, const Vector2 &) = &Vector2::Perp_Dot_Product;
// FUNCTION: BFME2 0x0007B342 size=37 name=?rva0007B342@Rva0007B342@@QAEXABV1@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0007B342::rva0007B342(const Rva0007B342 &a)
{
	if (a.X < X) X = a.X;
	if (a.Y < Y) Y = a.Y;
}
// FUNCTION: BFME2 0x0007B367 size=37 name=?rva0007B367@Rva0007B342@@QAEXABV1@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0007B342::rva0007B367(const Rva0007B342 &a)
{
	if (a.X > X) X = a.X;
	if (a.Y > Y) Y = a.Y;
}
// FUNCTION: BFME2 0x0007B38C size=58 name=??9@YA_NABVVector3@@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007B3C6 size=147 name=?Translate@Matrix3D@@QAEXABVVector3@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007B459 size=168 name=?transform_inplace@Rva0007B459MatrixArrayTransform@@QBEXPAVVector3@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0007B459MatrixArrayTransform::transform_inplace(Vector3 *inout, int count) const
{
	while (count--)
	{
		// since in==out, we need temps
		float x = (Row[0].X * inout->X + Row[0].Y * inout->Y + Row[0].Z * inout->Z + Row[0].W);
		float y = (Row[1].X * inout->X + Row[1].Y * inout->Y + Row[1].Z * inout->Z + Row[1].W);
		float z = (Row[2].X * inout->X + Row[2].Y * inout->Y + Row[2].Z * inout->Z + Row[2].W);
		inout->Set(x, y, z);
		++inout;
	}
}
// FUNCTION: BFME2 0x0007B501 size=192 name=?Transform_Vector@Matrix3D@@SAXABV1@ABVVector3@@PAV2@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007B5C1 size=7 name=?get@Rva0007B5C1DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007B5C8 size=112 name=?get_far_extent@@YAXABVVector3@@0PAV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "WWMath/colmathplane.h"
extern void (*const GetFarExtent)(const Vector3 &, const Vector3 &, Vector3 *) = &get_far_extent;
