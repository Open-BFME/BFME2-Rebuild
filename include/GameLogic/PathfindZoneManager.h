// PathfindZoneManager.h: the pathfinder's zone bookkeeping (Pathfinder +0x460; unit
// Pathfinder/pathfinder_zonemanager.cpp).
// Target facts (retail game.dat):
// - Ctor 0x00532361: a member at +0 sized by 0x5DC0, 0xFA1 dwords zeroed from
//   +0x1770C, an array of 0x14 elements of 0x38 bytes at +0x1B594 (ctor 0x00531FBE,
//   dtor 0x00531FCF), members at +0x1B9F4, two BooleanBitmapSets at +0x1BA08 and
//   +0x1BA1C, then +0x1BA30 = false, +0x1BA31 = true, zero +0x1BA34/+0x1BA38 and the
//   ICoord2D +0x1BA3C. SIZE is at least 0x1BA44 (no allocation site: it is embedded).
// - The zone blocks: +0x1BA38 is an array of column pointers, each column an array of
//   0x44-byte blocks; +0x1BA3C/+0x1BA40 are the block counts in x and y. A block covers
//   16x16 cells (IsPassable 0x00531512 and MarkDirty 0x00531431 divide by 16).
//   Block +0x34 is the passable byte IsPassable returns; +0x35 the block's dirty byte.
// - +0x1BA30: set by both MarkDirty forms and 0x00531481 (the manager is dirty).
// - +0x0C: one packed CellType per zone (CouldBeInEquivSet and InEquivSet index it by zone).
// The other members before +0x1BA30 are not recovered yet.
#pragma once
#ifndef BFME2_PATHFINDZONEMANAGER_H
#define BFME2_PATHFINDZONEMANAGER_H

#include <stddef.h>
#include "Common/GameType.h"
#include "Common/ICoord2D.h"
#include "Common/IRegion2D.h"

class PathfindCell;
class PathfindLayer;
class Xfer;
struct Disp32IntPair;
struct PathfindMoveCheck;

// A block's pair of zone values.
struct ZoneBlockZones
{
	Bool differ() const { return m_zone != m_previousZone; }

	Int m_zone;
	Int m_previousZone;
};

// One 16x16-cell zone block (0x44 bytes: IsPassable steps y by 0x44; the map's
// placeholder class Rva00531132). +0 counts the portal IDs held from +4 (at most 12:
// setPortal 0x00531132 stops adding at 12). Method names are provisional.
class ZoneBlock
{
public:
	enum { MAX_PORTALS = 12 };

	void setPortal(Bool add, Int portalID);					// 0x00531132
	Int getPortal(Int index);								// 0x0053117F

	Int m_numPortals;							// +0x00
	Int m_portals[MAX_PORTALS];					// +0x04
	UnsignedByte m_passable;					// +0x34, IsPassable's answer (an unsigned char: IsPassable and setPassable pass it through)
	Bool m_dirty;								// +0x35, set by MarkDirty
	UnsignedByte m_unk0x36[0x02];				// +0x36
	ZoneBlockZones m_zones;						// +0x38
	UnsignedByte m_unk0x40[0x04];				// +0x40
};

typedef char ZoneBlockSize[(sizeof(ZoneBlock) == 0x44) ? 1 : -1];

// A set of bit flags with a one-bit-per-word summary level, enumerated through a cursor (the ledger's
// BooleanBitmapSet: its constructor, SetBit and DoEnum carry the name). The zone manager holds two, at
// +0x1BA08 and +0x1BA1C.
class BooleanBitmapSet
{
public:
	BooleanBitmapSet(int numBits);

	void rva00530FC5();
	void SetBit(int bit);
	bool DoEnum(int *out);

private:
	unsigned int m_numBitsDiv32;		// +0x00, word count of the bit array
	unsigned int *m_bits;				// +0x04
	unsigned int *m_summaryBits;		// +0x08, one bit per word of m_bits
	unsigned int m_curBitDiv32;			// +0x0C, enumeration cursor (word)
	unsigned int m_curBit;				// +0x10, enumeration cursor (bit)
};

// What a locomotor asks of the zone grid (the ledger names the type in GetCollapseIndex's signature,
// which reads the surface mask at +0 and the flag byte at +0x0C; the words between are not recovered).
struct PathfindZoneParams
{
	Int m_acceptableSurfaces;					// +0x00, bit mask of passable surface kinds
	UnsignedInt m_unk0x04;						// +0x04
	UnsignedInt m_unk0x08;						// +0x08
	Bool m_0C;									// +0x0C
};

class PathfindZoneManager
{
public:
	// One zone cell, packed in a dword (the ledger's PathfindZoneManager::CellType, whose DoXfer writes
	// the fields in this order).
	struct CellType
	{
		UnsignedInt type : 3;
		UnsignedInt id : 6;
		UnsignedInt secondary : 6;
		UnsignedInt m_unk15 : 1;
		UnsignedInt m_unk16 : 1;
		UnsignedInt m_unk17 : 2;
		UnsignedInt bridge : 1;
		UnsignedInt m_unk20 : 12;

		void DoXfer(Xfer *xfer);								// 0x00531978
	};

	enum { MAX_ZONES = 24000 };	// the zone id pool's capacity, which the ctor passes to its members

	static Int GetCollapseIndex(const PathfindZoneParams &par);
	Bool CouldBeInEquivSet(UnsignedInt equivalent, UnsignedInt zone);
	Bool InEquivSet(UnsignedInt equivalent, UnsignedInt first, UnsignedInt second);
	UnsignedByte rva005316E0(UnsignedShort first, UnsignedShort second);

	enum { ZONE_BLOCK_SIZE = 16 };	// cells per block side

	UnsignedByte IsPassable(Int cellX, Int cellY);			// 0x00531512
	void MarkDirty(IRegion2D *cells);
	void MarkDirty(Int cellX, Int cellY);					// 0x00531431
	void clearPassableFlags();								// 0x005312BE (provisional name): every block's passable byte = false
	void markAllDirty();									// 0x00531481 (provisional name): the manager and every block dirty
	void markZonesDirty();									// 0x0052E112 (donor name)
	void setAllPassable();									// 0x00531300 (provisional name): every block's passable byte = true
	void setPassable(Int cellX, Int cellY, UnsignedByte passable);	// 0x005314C6 (provisional name)
	void setPortal(Int cellX, Int cellY, Bool add, Int portalID);	// 0x0053155E (provisional name): the block's setPortal
	Bool hasPortals(Int cellX, Int cellY);					// 0x005315C8 (provisional name): the block holds a portal
	Int GetPortal(Int cellX, Int cellY, Int index);			// 0x0053161A
	void get(Disp32IntPair &out);							// copies out m_zoneBlockExtent
	Bool hasZoneChanged(Int cellX, Int cellY);				// 0x00532069 (provisional name): the block's two zone values differ
	void Update(PathfindCell **map, PathfindLayer *layers, const IRegion2D &extent);	// the ledger's name: recalculates the zones of the map and its layers

	UnsignedShort GetAndUseNew();							// hands out a zone id: a released one first, else the next unused
	UnsignedByte ReleaseUse(UnsignedShort zone);			// drops one use; true when the id went back on the free list
	UnsignedByte IsUsed_SlowMethod(UnsignedShort zone);		// true unless the id is on either free list
	UnsignedShort rva00531FD4(const PathfindMoveCheck *check, UnsignedShort zone);
	UnsignedShort rva0053241F(const PathfindMoveCheck *check, UnsignedShort zone);

	// The zone id pool. Each link is the id's use count while it is in use, else the next free id.
	UnsignedShort m_zoneIdCapacity;				// +0x00, MAX_ZONES
	UnsignedShort m_firstFreeZoneId;			// +0x02, head of the free list (ids below m_numZoneIds)
	UnsignedShort m_releasedZoneIds;			// +0x04, head of the list ReleaseUse fills
	UnsignedShort m_numZoneIds;					// +0x06, ids handed out so far
	UnsignedShort *m_zoneIdLinks;				// +0x08, one link per id
	CellType m_cells[MAX_ZONES];				// +0x0C, one packed cell per zone
	UnsignedByte m_unk0x1770C[0x1BA30 - 0x1770C];	// +0x1770C, buckets, equivalence sets and bitmaps, not recovered
	Bool m_dirty;								// +0x1BA30
	Bool m_needToCalculateZones;				// +0x1BA31, true after construction; markZonesDirty 0x0052E112 sets it (donor name)
	UnsignedInt m_unk0x1BA34;					// +0x1BA34
	ZoneBlock **m_zoneBlocks;					// +0x1BA38, columns
	ICoord2D m_zoneBlockExtent;					// +0x1BA3C, block counts
};

typedef char PathfindZoneManager_size_CellType[(sizeof(PathfindZoneManager::CellType) == 4) ? 1 : -1];
typedef char PathfindZoneManager_off_m_numZoneIds[(offsetof(PathfindZoneManager, m_numZoneIds) == 0x06) ? 1 : -1];
typedef char PathfindZoneManager_off_m_zoneIdLinks[(offsetof(PathfindZoneManager, m_zoneIdLinks) == 0x08) ? 1 : -1];
typedef char PathfindZoneManager_off_m_cells[(offsetof(PathfindZoneManager, m_cells) == 0x0C) ? 1 : -1];
typedef char PathfindZoneManager_off_m_dirty[(offsetof(PathfindZoneManager, m_dirty) == 0x1BA30) ? 1 : -1];
typedef char PathfindZoneManager_off_m_zoneBlockExtent[(offsetof(PathfindZoneManager, m_zoneBlockExtent) == 0x1BA3C) ? 1 : -1];

#endif
