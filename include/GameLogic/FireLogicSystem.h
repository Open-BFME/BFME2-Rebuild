// FireLogicSystem.h: the map-wide flammability grid (TheFireLogicSystem). Objects
// that burn register with it; the grid cells carry fuel and burn limits.
// Layout: SubsystemInterface at the start, Snapshot after it. The four limit
// records are indexed by the terrain cell kind; the cell rows pointer follows them.
#pragma once
#ifndef BFME2_FIRELOGICSYSTEM_H
#define BFME2_FIRELOGICSYSTEM_H

#include <set>
#include "Common/GameType.h"
#include "Common/ICoord2D.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"
#include "GameLogic/LargeGroupAudio.h"

class Object;
class PolygonTrigger;
class Coord3D;
class ThingTemplate;
class Xfer;

// One flammability cell, 0x14 bytes.
struct FireCell
{
	UnsignedInt m_unk0;		// +0x00
	UnsignedShort m_fuel;		// +0x04
	UnsignedShort m_unk6;		// +0x06 burn rate, 0 when the cell does not burn
	UnsignedInt m_burnLimit : 10;	// +0x08 bits 0-9
	UnsignedInt m_field8 : 8;	// +0x08 bits 10-17
	UnsignedInt m_field12 : 12;	// +0x08 bits 18-29
	UnsignedInt m_flag30 : 1;	// +0x08 bit 30
	UnsignedInt m_flag31 : 1;	// +0x08 bit 31
	UnsignedInt m_unkC[2];		// +0x0C
};
// SIZE 0x14

// The per-terrain-kind caps a cell is clamped to, 0x18 bytes.
struct FireCellLimits
{
	UnsignedInt m_unk0[2];		// +0x00
	Int m_fuel;			// +0x08
	UnsignedInt m_field12;		// +0x0C
	UnsignedInt m_burnLimit;	// +0x10
	UnsignedInt m_field8;		// +0x14
};
// SIZE 0x18

// One object standing on one cell: linked into the cell's list and into the object's.
struct FireCellObject
{
	FireCellObject *m_nextObject;	// +0x00 the cell's next object
	FireCellObject *m_nextCell;	// +0x04 the object's next cell
	ObjectID m_objectID;		// +0x08
	UnsignedShort m_x;		// +0x0C
	UnsignedShort m_y;		// +0x0E
};
// SIZE 0x10

// World position of a grid cell's centre, as the burning-cell set orders it: x first, then y.
class Rva00285672 : public LargeGroupAudioSubject, public Snapshot
{
public:
	bool rva00285672(const Rva00285672 &other) const;	// less than

	ICoord2D m_pos;			// +0x08
};

// A burning cell ("FireLogicSystem::BurningCell" in the save game), a subject of the large-group audio system.
class Rva00285BEC : public Rva00285672
{
public:
	Rva00285BEC(Int x, Int y);
	Rva00285BEC(const Rva00285BEC &other);
	virtual ~Rva00285BEC();

	void rva002856CF();	// hands a cell that is not registered yet to updateSubject
	void rva00285708();	// registers the cell with the audio system
	void rva0028572A();	// takes the cell off the audio system

	virtual Rva004ABA81Pair rva004ABA81() const;
	virtual Rva004ABA81Pair getPosition() const;
	virtual const BitFlags<591> &getRecordedModelConditions() const;
	virtual const BitFlags<591> &rva004ABAAA() const;
	virtual const BitFlags<101> &getRecordedStatusBits() const;
	virtual const BitFlags<101> &rva004ABAB3() const;
	virtual UnsignedShort getUnitWeight();
	virtual LargeGroupAudioKeyMap *get() const;
	virtual Bool rva004ABACB();
	virtual Bool getRecordedNeutralControlled() const;
	virtual Int getRecordedFrame() const;

protected:
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

public:
	Int m_unk10;			// +0x10 frame the audio system was told of the cell, -1 before
};
// SIZE 0x14

inline bool operator<(const Rva00285BEC &left, const Rva00285BEC &right) { return left.rva00285672(right); }

typedef _STL::_Rb_tree<Rva00285BEC, Rva00285BEC, _STL::_Identity<Rva00285BEC>,
	_STL::less<Rva00285BEC>, _STL::allocator<Rva00285BEC> > BurningCellTree;

// The tree frees its nodes on the game heap, which FireLogicSystem.cpp is not set up for.
extern template void BurningCellTree::clear();

struct Rva00286214Node : public _STL::_Rb_tree_node<Rva00285BEC>
{
};

struct Rva002860CFIterator
{
	Rva002860CFIterator(_STL::_Rb_tree_node_base *node) { m_node = node; }
	Rva002860CFIterator(const Rva002860CFIterator &other) { m_node = other.m_node; }

	const Rva00285BEC &operator*() const { return static_cast<Rva00286214Node *>(m_node)->_M_value_field; }
	const Rva00285BEC *operator->() const { return &static_cast<Rva00286214Node *>(m_node)->_M_value_field; }
	Rva002860CFIterator &operator++() { m_node = _STL::_Rb_global<bool>::_M_increment(m_node); return *this; }
	Bool operator==(const Rva002860CFIterator &other) const { return m_node == other.m_node; }

	_STL::_Rb_tree_node_base *m_node;
};

typedef _STL::pair<Rva002860CFIterator, Bool> BurningCellInsertResult;

// The set of burning cells. The three classes stand for one set: the ledger names its functions after different owners.
class Rva0028688A : public BurningCellTree
{
public:
	BurningCellInsertResult rva00286E33(const Rva00285672 &key);	// inserts a copy unless the key is present
	Rva002860CFIterator first() const { return _M_header._M_data->_M_left; }
	Rva002860CFIterator last() const { return _M_header._M_data; }	// past the last cell
};

class Rva002860CFHost : public Rva0028688A
{
public:
	void rva002860CF(Rva002860CFIterator position);	// erases the element
};

class Rva00286214 : public Rva002860CFHost
{
public:
	Rva00286214Node *rva00286214(const Rva00285672 *key);	// the element's node, the header when absent
	BurningCellInsertResult rva00287B2A(const Rva00285672 *key);	// inserts a copy unless the cell is present
	BurningCellInsertResult insert(const Rva00285BEC &cell) { return rva00287B2A(&cell); }
	void erase(Rva002860CFIterator position);
};
// SIZE 0x0C

class FireLogicSystem : public SubsystemInterface, public Snapshot
{
public:
	virtual ~FireLogicSystem();									// slot 0
	virtual void init();										// slot 1
	virtual void reset();										// slot 9
	virtual void update();										// slot 10

	virtual const char *GetSnapshotName() const;	// Snapshot slot 2
	virtual void xfer(Xfer *xfer);	// Snapshot slot 3

	void ResetCellToOriginalFlammability(Int x, Int y);
	void ChangeCellToObjectFlammability(Int x, Int y, const ThingTemplate *tmpl);
	void RegisterObject(Object *obj);
	void UnregisterObject(Object *obj);

	void ChangeBurnRate(Int left, Int right, Int y, Int delta, Bool onlyBurning);
	void ChangeBurnRate(const Coord3D *pos, const Coord3D *dir, Real threshold, Int left, Int right, Int y, Int delta, Bool onlyBurning);
	void ChangeFuelInArea(Real *pos, Real radius, Int fuel, Int burnLimit, Int field8, Int field12, Bool onlyBurning);
	void rva00285DC5(Int left, Int right, Int y, Int fuel, Int burnLimit, Int field8, Int field12, Bool onlyBurning);
	void ChangeBurnRateInArea(const Coord3D *pos, Real radius, Int delta, Bool onlyBurning);
	void ChangeBurnRateInArea(const Coord3D *pos, Real radius, const Coord3D *dir, Real threshold, Int delta, Bool onlyBurning);

	void setWeatherFireSetting(Int setting) { m_weatherFireSetting = setting; }
	Int getCellKind(Int x, Int y);	// kind of the cell under a world position, 0 when out of range
	void rva00286CC4();	// frees the grid
	void NewMap();
	UnsignedInt rva00285860(const Coord3D *pos);	// burn rate of the cell under a world position, 0 when out of range
	Bool rva00286772(const PolygonTrigger *trigger, Int burnRate);	// whether a cell in the area burns at this rate or higher
	void rva002872BA(const PolygonTrigger *trigger, Int delta, Bool onlyBurning);	// changes the burn rate of the area's cells
	void rva00287519(Int burnRate);	// walks every grid cell
	void rva0028641F(UnsignedInt id, const Coord3D *pos);	// TerrainLogic hands it each tree it removes

private:
	void setObjectRegistered(Object *obj, Bool registered);
	// Links the object to the cell and returns the new link, or NULL when it was linked already or is taken off.
	FireCellObject *rva00286D4E(ObjectID id, Int x, Int y, Bool add);

	FireCellLimits m_limits[4];		// +0x10
	FireCell **m_cells;			// +0x70
	FireCell *m_storage;			// +0x74 the rows' shared cell block
	Int m_numRows;				// +0x78
	Int m_numCols;				// +0x7C
	Int m_unk80;				// +0x80
	Rva00286214 m_unk84;			// +0x84 the burning cells
	UnsignedByte m_unk90[8];		// +0x90
	Int m_weatherFireSetting;		// +0x98 written by GlobalWeatherSystem::setWeather
	void (*m_cellChanged)(Int x, Int y);	// +0x9C told when a cell starts or stops burning
	UnsignedByte m_unkA0[4];		// +0xA0
};

#endif
