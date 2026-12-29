// PartitionManagerImpl.h: the implementation object PartitionManager forwards to
// (PartitionManager::m_impl). SIZE 0x124 (PartitionManager's constructor 0x006253F0).
// The clients are kept in 21 quadtrees over the ground plane. Each tree is one array
// of cells: a cell is followed by its four children, each with all its own children.
#pragma once
#include <vector>
#include "Common/GameType.h"
#include "Common/Region3D.h"
#include "GameLogic/ObjectIterator.h"
#include "GameLogic/PartitionManager.h"

class Object;
class Coord3D;
class PartitionFilter;
class Xfer;
struct Region3D;
struct PartitionDistanceRange;

// The struct and member names are PROVISIONAL.
struct PartitionCell
{
	Int m_numObjects;						// in the cells below, not in this one
	PartitionManager::Data *m_first;
};

class PartitionManagerImpl
{
public:
	enum { MAX_TREES = 21 };				// no player, then players 0 to 19

	void handle();
	void setExtent(const Region3D *extent);
	void SetTreeDepth(UnsignedInt depth);
	void registerObject(Object *object);
	void unregisterObject(Object *object);
	Object *getClosestObject(const Coord3D *pos, Real maxDist, const PartitionDistanceRange *range,
		Int distanceType, PartitionFilter *filter);
	ObjectIterator getObjectsInRange(const Coord3D *pos, Real maxDist, const PartitionDistanceRange *range,
		Int distanceType, PartitionFilter *filter, Int order);
	void xfer(Xfer *xfer);

	// The column (x) or row (y) of the smallest cell at a position, clamped to the grid. The grid is square, so on the
	// extent's shorter side it reaches past the extent.
	UnsignedInt bfmeIndexER(Real x);		// 0x00626FB0
	UnsignedInt bfmeIndexES(Real y);		// 0x00627020

private:
	Region3D m_extent;						// +0x000
	_STL::vector<PartitionCell> m_trees[MAX_TREES];	// +0x018
	PartitionManager::Data *m_data;			// +0x114 the first of all clients' data
	Real m_oneOverSize;						// +0x118 1 / the longer of the extent's x and y sides
	UnsignedInt m_cellsPerSide;				// +0x11C a power of two (SetTreeDepth 0x00627E40)
	PartitionManager::Data *m_dirtyData;	// +0x120 linked by Data::makeDirty 0x00625840
};
typedef char PartitionManagerImplSizeCheck[(sizeof(PartitionManagerImpl) == 0x124) ? 1 : -1];
