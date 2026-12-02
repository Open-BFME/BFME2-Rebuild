#pragma once

#include "Common/GameType.h"
#include "Common/Region3D.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"

// A world position the grid reads. Callers pass a Coord3D's x and y.
struct BfmePointFC
{
	Real x;
	Real y;
};

// Told about a cell whenever its taint level is set.
typedef void (*TaintCellCallback)(Int x, Int y, Int level);

// One grid cell. SIZE 0xC.
class BfmeCellFC
{
public:
	BfmeCellFC() : m_level(0x80), m_state(0), m_ownerID(-1) {}
	~BfmeCellFC() {}

	Int rva006C0BC0(Int *ownerID) const;
	void bfmeUpdate(Int level, Bool absolute, Int ownerID);

	UnsignedByte m_level;		// +0x0 0x80 is neutral
	Int m_state;				// +0x4 0 neutral, 1 above neutral, 2 below
	Int m_ownerID;				// +0x8 -1 when no object owns the level
};

// The taint grid behind BfmeTaintManager. SIZE 0x30.
class TaintManagerImpl
{
	friend class BfmeRangeUpdaterFC;

public:
	TaintManagerImpl();
	~TaintManagerImpl() { delete[] m_cells; }

	Int rva006C0860(Real x) const;
	Int rva006C0890(Real y) const;
	Int rva006C08C0(Real distance) const;
	BfmeCellFC *bfmeCellAtWorld(Real x, Real y) const;
	BfmeCellFC *rva006C0C60(Int x, Int y);
	void bfmeGetCellRange(BfmeCellFC **first, BfmeCellFC **last, Int x0, Int x1, Int y);
	void rva006C0DA0();
	Int rva006C0DF0(Int x, Int y, Int *ownerID);
	Int rva006C0E40(const BfmePointFC *point, Int *ownerID);
	Int rva006C0E70(Int x, Int y);
	Int rva006C0EB0(const BfmePointFC *point) const;
	void _ReallocCells(Region3D extent, Real cellSize);
	void SetExtents(const Region3D *extent, Real cellSize);
	void ChangeTaintLevel(Int x, Int y, Int radius, Int level, Bool absolute, Int ownerID);

private:
	Region3D m_extent;			// +0x00
	Real m_cellSize;			// +0x18
	Real m_invCellSize;			// +0x1C
	Int m_width;				// +0x20 cells across
	Int m_height;				// +0x24 cells down
	BfmeCellFC *m_cells;		// +0x28 m_width * m_height cells, row by row
	TaintCellCallback m_callback;	// +0x2C
};

// Applies one level change to each cell of a row span. SIZE 0x10.
class BfmeRangeUpdaterFC
{
public:
	BfmeRangeUpdaterFC(TaintManagerImpl *impl, Int level, Bool absolute, Int ownerID)
		: m_impl(impl), m_level(level), m_ownerID(ownerID), m_absolute(absolute) {}

	void operator()(Int x0, Int x1, Int y);

private:
	TaintManagerImpl *m_impl;	// +0x0
	Int m_level;				// +0x4
	Int m_ownerID;				// +0x8
	Bool m_absolute;			// +0xC
};

// Calls the updater once for each row span of a filled circle of cells.
void bfmeRasterCircleFC(Int centerX, Int centerY, Int radius, BfmeRangeUpdaterFC updater);

// Construction initializes the subsystem, the snapshot base, and the grid implementation.
class BfmeTaintManager : public SubsystemInterface, public Snapshot
{
public:
	BfmeTaintManager();
	virtual ~BfmeTaintManager();

	virtual void init();
	// The native reset slot dispatches the virtual initialization slot.
	virtual void reset() { init(); }
	virtual void update();

	void rva006C0800(void (*callback)(int, int, int));
	UnsignedByte rva006C0840(Int x, Int y);
	Int rva006C0850(const BfmePointFC *point, Int *ownerID);
	void bfmeApplyCircleWorld(const BfmePointFC *center, float radius, int strength,
		bool flag, int objectID);

protected:
	virtual void loadPostProcess() {}
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

private:
	// Allocated by the constructor and used by the taint-grid forwards.
	TaintManagerImpl *m_impl;
};

// The game-engine initializer allocates this extent before calling the constructor.
typedef char BfmeTaintManagerSizeCheck[sizeof(BfmeTaintManager) == 0x14 ? 1 : -1];

extern BfmeTaintManager *TheTaintManager;
