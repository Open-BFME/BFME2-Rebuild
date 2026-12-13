// InvisibilityManager.h: GameLogic+0x178's manager, named by its retail snapshot
// string. SIZE 0x18.
// Target facts: GameLogic::init news 0x18 bytes for it. Its vtable follows
// Snapshot's order: deleting destructor, loadPostProcess (empty), GetSnapshotName
// ("InvisibilityManager"), xfer. It keeps one record per object, keyed by the
// object's ID; the map's key is spelled int in the ledger.
#pragma once
#ifndef BFME2_INVISIBILITYMANAGER_H
#define BFME2_INVISIBILITYMANAGER_H

#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "Common/BitFlags.h"
#include "Common/UpgradeMaskType.h"
#include "GameLogic/Weapon.h"
#include <list>
#include <map>

class Object;
class Coord3D;
class Xfer;
struct Rva004393D6Entry;

// The filter a reveal carries. SIZE 0xB8.
class Rva002542F3Member
{
public:
	Rva002542F3Member();

	Int m_00;								// +0x00
	ObjectStatusMaskType m_statusA;			// +0x04
	Real m_14;								// +0x14
	Int m_18;								// +0x18 the constructor sets 2
	UpgradeMaskType m_upgrades;				// +0x1C
	Int m_9C;								// +0x9C
	Int m_A0;								// +0xA0
	Int m_A4;								// +0xA4
	ObjectStatusMaskType m_statusB;			// +0xA8
};

// One reveal on a record. SIZE 0xC4.
class Rva004382FC
{
public:
	void rva00438758(Xfer *xfer);

	Rva002542F3Member m_filter;				// +0x00
	UnsignedInt m_startFrame;				// +0xB8
	UnsignedInt m_duration;					// +0xBC
	Bool m_permanent;						// +0xC0 a permanent reveal never expires
};

// The record kept per object. SIZE 0x10.
struct Rva004393D6
{
	std::list<Rva004382FC> m_reveals;		// +0x00
	UnsignedInt m_revealedUntil;			// +0x04
	UnsignedInt m_08;						// +0x08
	UnsignedInt m_0C;						// +0x0C
};

// Scratch state one update pass fills. SIZE 0x24.
struct Rva004389DBInfo
{
	Rva004389DBInfo();

	Int m_00;								// +0x00
	Bool m_04;								// +0x04
	Int m_08;								// +0x08
	Int m_0C;								// +0x0C
	ObjectStatusMaskType m_status;			// +0x10
	Bool m_20;								// +0x20
};

// A weapon slot and the flag bit that asks whether it fired last frame.
struct InvisibilityWeaponSlotFlag
{
	UnsignedInt flag;
	WeaponSlotType slot;
};

class InvisibilityManager : public Snapshot
{
public:
	virtual ~InvisibilityManager() {}

	void rva0043822E(Rva004393D6 *record, UnsignedInt delay);
	Int rva004383EB(Object *object);
	void rva0043846D(Object *object);
	void rva004384F2(Object *object, Int value);
	Bool rva004387B1(Object *object, UnsignedInt frames);
	void rva0043888E(Rva004393D6 *record);
	void rva004389DB(Object *object, Rva004389DBInfo *info, Int mode);
	void rva00438D58(Object *object);
	Bool rva00438E5B(Object *object, Int kind, Rva004393D6 *record, Rva004389DBInfo *info, UnsignedInt delay);
	void rva00438FF4(Xfer *xfer);
	Bool rva00439428(Object *object, const Coord3D *pos, Rva004393D6Entry *entry, Int a, Int b, ObjectID *id);
	Bool rva004395D3(Object *object, const Coord3D *pos, Rva004393D6Entry *entry);
	Int rva0043966A(Object *object, const Coord3D *pos, Rva004393D6 *record, Rva004389DBInfo *info);
	Bool rva0043979D(Object *object, Rva004393D6 *record);
	void rva00439965();
	void rva00439CF7(Object *object,int duration,const void *nugget); // InvisibilitySpecialPower::doSpecialPowerAtObject calls it on TheGameLogic+0x178
	Bool detected(Object *object, Object *source, Int a, Int b);
	void rva00439F3F(Xfer *xfer);

protected:
	virtual void loadPostProcess() {}
	virtual const char *GetSnapshotName() const { return "InvisibilityManager"; }
	virtual void xfer(Xfer *xfer);

private:
	std::map<Int, Rva004393D6> m_records;	// +0x04
	Real m_10;								// +0x10 reset sets 1.0
	UnsignedInt m_nextCleanupFrame;			// +0x14
};

#endif
