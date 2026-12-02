// cl: /O1 /arch:SSE2
// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#include "Common/Coord2D.h"
#include "Common/Coord3D.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0025F406 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0025F406 size=589 name=?ClipLine2D@@YA_NPAUICoord2D@@000PAUIRegion2D@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x0025F653 size=274 name=?IntersectLine2D@@YA_NPBVCoord2D@@000PAV1@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
extern "C" const Coord2D reallyFarPoint;

Bool IntersectLine2D(const Coord2D *a, const Coord2D *b, const Coord2D *c, const Coord2D *d, Coord2D *intersection)
{
	if (!a || !b || !c || !d)
		return false;

	Real r, s, denom;

	denom = ((b->x - a->x) * (d->y - c->y) - (b->y - a->y) * (d->x - c->x));
	if (denom == 0)
		return false;

	r = ((a->y - c->y) * (d->x - c->x) - (a->x - c->x) * (d->y - c->y)) / denom;
	s = ((a->y - c->y) * (b->x - a->x) - (a->x - c->x) * (b->y - a->y)) / denom;

	if (0 <= r && r <= 1 && 0 <= s && s <= 1) {
		if (intersection) {
			intersection->x = a->x + r * (b->x - a->x);
			intersection->y = a->y + r * (b->y - a->y);
		}
		return true;
	}

	return false;
}
// FUNCTION: BFME2 0x0025F765 size=89 name=?PointInsideArea2D@@YA_NPBVCoord2D@@0H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Bool PointInsideArea2D(const Coord2D *ptToTest, const Coord2D *area, const Int numPointsInArea)
{
	int numIntersections = 0;
	for (int i = 0; i < numPointsInArea; ++i) {
		if (IntersectLine2D(ptToTest, &reallyFarPoint, &area[i], &area[(i + 1) % numPointsInArea], NULL)) {
			++numIntersections;
		}
	}
	return (numIntersections % 2 == 1);
}
// FUNCTION: BFME2 0x0025F7BE size=58 name=?Coord3DInsideRect2D@@YA_NPBVCoord3D@@PBVCoord2D@@1@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
Bool Coord3DInsideRect2D(const Coord3D *inputPoint, const Coord2D *tl, const Coord2D *br)
{
	if (inputPoint->x >= tl->x && inputPoint->x <= br->x && inputPoint->y >= tl->y && inputPoint->y <= br->y)
		return TRUE;
	return FALSE;
}
// FUNCTION: BFME2 0x0025F7F8 size=117 name=?ScaleRect2D@@YAXPAVCoord2D@@0M@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void ScaleRect2D(Coord2D *tl, Coord2D *br, Real scaleFactor)
{
	Real deltaWidth = (br->x - tl->x) * (scaleFactor - 1.0f) * 0.5f;
	Real deltaHeight = (br->y - tl->y) * (scaleFactor - 1.0f) * 0.5f;
	tl->x -= deltaWidth;
	tl->y -= deltaHeight;
	br->x += deltaWidth;
	br->y += deltaHeight;
}
// FUNCTION: BFME2 0x0025F86D size=169 name=?PointInsideArea2D@@YA_NPBVCoord3D@@0H@Z evidence=X:retail PE exports class Coord3D: ??0Matrix4D@@QAE@ABVCoord3D@@@Z tier=B hypothesis:mm1-gap-unit
Bool PointInsideArea2D(const Coord3D *ptToTest, const Coord3D *area, Int numPointsInArea)
{
	int numIntersections = 0;
	Coord2D pt2D, area2D1, area2D2;
	pt2D.x = ptToTest->x;
	pt2D.y = ptToTest->y;

	for (int i = 0; i < numPointsInArea; ++i) {
		area2D1.x = area[i].x;
		area2D1.y = area[i].y;
		area2D2.x = area[(i + 1) % numPointsInArea].x;
		area2D2.y = area[(i + 1) % numPointsInArea].y;
		if (IntersectLine2D(&pt2D, &reallyFarPoint, &area2D1, &area2D2, NULL)) {
			++numIntersections;
		}
	}
	return (numIntersections % 2 == 1);
}
