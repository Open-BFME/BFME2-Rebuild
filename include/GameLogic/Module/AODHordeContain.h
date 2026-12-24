#pragma once
#ifndef BFME2_A_O_D_HORDE_CONTAIN_H
#define BFME2_A_O_D_HORDE_CONTAIN_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/Module/HordeContain.h"
#include "Common/Coord3D.h"

class Thing;
class ModuleData;
class Xfer;

// One recorded step of the horde's path: where it stood and which way it faced.
struct AODHordePathPoint
{
	Coord3D m_position;
	Real m_angle;
};
typedef char AODHordePathPoint_size[(sizeof(AODHordePathPoint) == 0x10) ? 1 : -1];

// A record the constructor zeroes; the third member is a position.
struct AODHordeTrackRecord
{
	AODHordeTrackRecord()
	{
		m_unk0x00 = 0.0f;
		m_unk0x04 = 0.0f;
		m_position.x = 0.0f;
		m_position.y = 0.0f;
		m_position.z = 0.0f;
		m_unk0x14 = false;
	}
	Real m_unk0x00;
	Real m_unk0x04;
	Coord3D m_position;
	Bool m_unk0x14;
};
typedef char AODHordeTrackRecord_size[(sizeof(AODHordeTrackRecord) == 0x18) ? 1 : -1];

enum { AOD_HORDE_PATH_POINTS = 60, AOD_HORDE_TRACK_RECORDS = 20 };

// The tracked-unit snapshot extends the shared horde layout.
typedef char AODHordeContain_base_size[(sizeof(HordeContain) == 0x30C) ? 1 : -1];

class AODHordeContain : public HordeContain
{
public:
	AODHordeContain(Thing *thing, const ModuleData *moduleData);
	static Module *friend_newModuleInstance(Thing *thing, const ModuleData *moduleData);
	virtual NameKeyType getModuleNameKey() const;
	virtual void onContaining(Object *obj, Bool wasSelected);
	virtual ~AODHordeContain();

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);
	virtual void loadPostProcess();	// 0x0047A69F, shared with HorseHordeContain

public:
	virtual void rva00474519(Int);	// primary slot 33, 0x0047B690
	virtual void rva00470DC1();	// primary slot 35, 0x0047A77E
	virtual void rva00474842(Object *unit, const Coord3D *position, Real angle, Bool flag);	// primary slot 36, 0x0047A895
	virtual Bool rva00470B21();	// primary slot 37, the shared `xor al,al; ret` 0x0047A699
	virtual Coord3D getUnitsIntendedPosition(Object *unit, Real *angle);	// HordeContainInterface slot 7, 0x0047AC8F
	void rva0047A413();
	void refreshTrackedLargeUnit();
	Int rva0047A6ED() const;
	void rva0047A729(const Coord3D *position);
	_STL::vector<AODHordeTrackRecord> m_unk0x30C;
	ObjectID m_unk0x318;
	UnsignedInt m_unk0x31C;                        // +0x31C; xfer UnsignedInt
	Coord3D m_unk0x320;                            // +0x320; xfer Coord3D
	Real m_unk0x32C;
	Real m_unk0x330;
	Real m_unk0x334;                               // +0x334; xfer Real
	AODHordePathPoint m_pathPoints[AOD_HORDE_PATH_POINTS];	// newest first
	Int m_pathPointCount;
	AODHordeTrackRecord m_unk0x6FC[AOD_HORDE_TRACK_RECORDS];
	Int m_unk0x8DC;
};
typedef char AODHordeContain_size[(sizeof(AODHordeContain) == 0x8E0) ? 1 : -1];
typedef char AODHordeContain_off_m_unk0x318[(offsetof(AODHordeContain, m_unk0x318) == 0x318) ? 1 : -1];
typedef char AODHordeContain_off_m_unk0x31C[(offsetof(AODHordeContain, m_unk0x31C) == 0x31C) ? 1 : -1];
typedef char AODHordeContain_off_m_unk0x320[(offsetof(AODHordeContain, m_unk0x320) == 0x320) ? 1 : -1];
typedef char AODHordeContain_off_m_pathPointCount[(offsetof(AODHordeContain, m_pathPointCount) == 0x6F8) ? 1 : -1];
typedef char AODHordeContain_off_m_unk0x8DC[(offsetof(AODHordeContain, m_unk0x8DC) == 0x8DC) ? 1 : -1];
typedef char AODHordeContain_off_m_unk0x334[(offsetof(AODHordeContain, m_unk0x334) == 0x334) ? 1 : -1];

#endif
