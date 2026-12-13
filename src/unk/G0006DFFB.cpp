// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0006DFFB name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/RiderChangeContain.h"
// FUNCTION: BFME2 0x0006DFFB size=7 name=?get@Rva0006DFFBDwordField@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0006E002 size=7 name=?get@Rva0006E002ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0006E009 size=7 name=?get@AIUpdateInterface@@QBEHXZ evidence=S:strong (caller-field) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0006E010 size=13 name=?set@Rva0006E010DwordSlot@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0006E01D size=7 name=?get@RiderChangeContain@@QBEHXZ evidence=S:strong (vtable-slot) tier=B hypothesis:mm1-gap-unit
Int RiderChangeContain::get() const
{
	return m_unk0x138;
}
#include "WWMath/Vector3.h"
// FUNCTION: BFME2 0x0006E024 size=7 name=?get@Rva0006E024ByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0006E02B size=7 name=?get@Rva0006E02BByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0006E032 size=7 name=?get@Rva0006E032FloatField@@QBEMXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0006E039 size=17 name=?rva0006E039@Rva0006E039@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0006E04A size=7 name=?get@Rva0006E04AByteField@@QBEEXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0006E051 size=63 name=??K@YA?AVVector3@@ABV0@M@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0006E090 size=55 name=?Add@Vector3@@SAXABV1@0PAV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void (*Vector3Add)(const Vector3 &, const Vector3 &, Vector3 *) = &Vector3::Add;
// FUNCTION: BFME2 0x0006E0C7 size=55 name=?Subtract@Vector3@@SAXABV1@0PAV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void (*Vector3Subtract)(const Vector3 &, const Vector3 &, Vector3 *) = &Vector3::Subtract;
// FUNCTION: BFME2 0x0006E0FE size=49 name=?Scale@Vector3@@QAEXABV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
