#include "GameClient/Rva000677CAHost.h"

// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0006DC8E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0006DC8E size=195 name=?updateView@Rva000677CAHost@@QAEX_NHHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva000677CAHost::updateView(Bool full, Int minX, Int maxX, Int minY, Int maxY)
{
	Int width = m_map->getXExtent();
	Int height = m_map->getYExtent();

	if (m_view.size() != (size_t)(width * height)) {
		m_view.resize(width * height, false);
	}

	if (!full) {
		minX = 0;
		maxX = width;
		minY = 0;
		maxY = height;
	}

	for (Int y = minY; y < maxY; ++y) {
		for (Int x = minX; x < maxX; ++x) {
			m_view[x + y * width] = rva000677CA(x, y, m_viewHeight);
		}
	}
}
