// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G000CA1EE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x000CA1EE size=256 name=?fillInsert@Rva000CA1EEVector@@QAEXPAVCoord3D@@IABU2@@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
#include <vector>
#include "Common/Coord3D.h"

void insertCoordRun(_STL::vector<Coord3D> *vec, Coord3D *pos, unsigned int count, const Coord3D &value)
{
	vec->insert(pos, count, value);
}
