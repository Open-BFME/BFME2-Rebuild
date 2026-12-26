// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0015F590 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Rva0015F560.h"


// FUNCTION: BFME2 0x0015F590 size=46 name=?rva0015F590@Rva0015F560@@QAEXMMMM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva0015F560::rva0015F590(float a, float b, float c, float d)
{
	m_a = a;
	m_b = b;
	m_c = c;
	m_d = d;
}

#include "WWMath/Quaternion.h"

// FUNCTION: BFME2 0x0015F5C0 size=31 name=?Make_Identity@Quaternion@@QAEXXZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Taking the address emits the standalone copy of the inline method.
void (Quaternion::*QuaternionMakeIdentity)(void) = &Quaternion::Make_Identity;
// FUNCTION: BFME2 0x0015F5E0 size=232 name=??D@YA?AVQuaternion@@ABV0@0@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// The quaternion product is a header inline; taking its address emits the standalone copy.
Quaternion (*QuaternionMultiply)(const Quaternion &, const Quaternion &) = &operator*;
// FUNCTION: BFME2 0x0015F6D0 size=306 name=?Rotate_Vector@Quaternion@@QBEXABVVector3@@PAV2@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// The vector rotation is a header inline as well; same reason.
void (Quaternion::*QuaternionRotateVector)(const Vector3 &, Vector3 *) const = &Quaternion::Rotate_Vector;
// FUNCTION: BFME2 0x0015F810 size=271 name=?multiply@Rva0015F810QuaternionPrefix@@QAEXABU1@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0015F9E0 size=567 name=?rva0015F9E0@Rva0015F920@@SAXABV1@0PAV1@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0015FC20 size=607 name=?compose@RigidTransform@@QAEXABU1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0015FE80 size=322 name=?rva0015FE80@Rva0015F920@@QAEXABUGapVec3@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
