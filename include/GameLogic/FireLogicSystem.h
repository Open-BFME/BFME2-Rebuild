// FireLogicSystem.h: the map-wide flammability grid (TheFireLogicSystem). Objects
// that burn register with it; the grid cells carry fuel and burn limits.
// Layout: SubsystemInterface at the start, Snapshot after it. The four limit
// records are indexed by the terrain cell kind; the cell rows pointer follows them.
#pragma once
#ifndef BFME2_FIRELOGICSYSTEM_H
#define BFME2_FIRELOGICSYSTEM_H

#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"

class Object;
class Coord3D;
class ThingTemplate;
class Xfer;

// One flammability cell, 0x14 bytes.
struct FireCell
{
	UnsignedInt m_unk0;		// +0x00
	UnsignedShort m_fuel;		// +0x04
	UnsignedShort m_unk6;		// +0x06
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
	void rva00287519(Int burnRate);	// walks every grid cell
	void rva0028641F(UnsignedInt id, const Coord3D *pos);	// TerrainLogic hands it each tree it removes

private:
	void setObjectRegistered(Object *obj, Bool registered);

	FireCellLimits m_limits[4];		// +0x10
	FireCell **m_cells;			// +0x70
	FireCell *m_storage;			// +0x74 the rows' shared cell block
	Int m_numRows;				// +0x78
	Int m_numCols;				// +0x7C
	UnsignedByte m_unk80[0x18];		// +0x80
	Int m_weatherFireSetting;		// +0x98 written by GlobalWeatherSystem::setWeather
	void (*m_cellChanged)(Int x, Int y);	// +0x9C told when a cell starts or stops burning
	UnsignedByte m_unkA0[4];		// +0xA0
};

extern FireLogicSystem *TheFireLogicSystem;

#endif
