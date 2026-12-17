// cl: /O1
#include "WWMath/Matrix3D.h"
#include "Apt/AptRef.h"
#include "GameClient/WaterRenderBox.h"

extern bool bfmeCameraProjectionOverride;

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0007DE26 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0007DE26 size=67 name=?rva0007DE26@Rva0007DE26@@QBE?AV1@M@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007DE69 size=37 name=?D3DXVec4Dot@@YAMPBUD3DXVECTOR4@@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007DE8E size=12 name=??AMatrix3D@@QAEAAVVector4@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Retail keeps an uncalled out-of-line copy of the header inline; taking its address emits it.
Vector4 &(Matrix3D::*Matrix3DIndex)(int) = &Matrix3D::operator[];
// FUNCTION: BFME2 0x0007DEAF size=8 name=?enable@Rva0007DEAFByteOneSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007DEB7 size=7 name=?get@Rva0007DEB7DwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007DEBE size=10 name=?rva0007DEBE@@YAX_N@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void rva0007DEBE(bool enabled)
{
	bfmeCameraProjectionOverride = enabled;
}
// FUNCTION: BFME2 0x0007DEEF size=24 name=?Release@AptRefTarget@@QAEXXZ evidence=X:map request tier=B hypothesis:mm1-gap-unit
void AptRefTarget::Release()
{
	--m_refCount;
	if (m_refCount <= 0)
		::delete this;
}
// FUNCTION: BFME2 0x0007DF14 size=40 name=?rva0007DF14@@YAMM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
float rva0007DF14(float value)
{
	if (value > 0.0f)
		return 1.0f;
	if (value < 0.0f)
		return -1.0f;
	return 0.0f;
}
// FUNCTION: BFME2 0x0007DF3C size=15 name=?Cos@WWMath@@SAMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "WWMath/wwmath.h"
float (*WWMathCos)(float) = &WWMath::Cos;
// FUNCTION: BFME2 0x0007DF4B size=60 name=?Rotate@Vector2@@QAEXMM@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "WWMath/Vector2.h"
void (Vector2::*Vector2Rotate)(Real, Real) = &Vector2::Rotate;
// FUNCTION: BFME2 0x0007DF87 size=44 name=??GVector3@@QBE?AV0@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007DFB3 size=54 name=??D@YA?AVVector3@@MABV0@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007E00F size=7 name=?get@Rva0007E00FDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007E016 size=20 name=?rva0007E016@Rva0007E016@@QAEHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0007E02A size=16 name=?rva0007E02A@Rva0007E02A@@QAEPAXPAX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void *Rva0007E02A::rva0007E02A(void *region)
{
	getSurfaceRegion(static_cast<Region2D *>(region));
	return region;
}
