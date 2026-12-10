// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0025E9DE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0025E9DE size=80 name=?rva0025E9DE@Rva0025E9DE@@QAEXMMMMMMM@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
#include "GameClient/View.h"

void ViewLocation::init(Real x, Real y, Real z, Real angle, Real pitch, Real zoom, Real unk0x1C)
{
	m_pos.x = x;
	m_pos.y = y;
	m_pos.z = z;
	m_angle = angle;
	m_pitch = pitch;
	m_zoom = zoom;
	m_unk0x1C = unk0x1C;
	m_valid = true;
}
