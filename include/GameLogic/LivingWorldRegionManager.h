// The region manager's constructor 0x0021042D installs its Snapshot table
// at +0 (0x007E4358) and the turn observer at +4 (0x007E4350). It registers
// the observer in the LivingWorldLogic list. The allocation is 0x40 bytes.
#pragma once

#include "Common/AsciiString.h"
#include "Common/Snapshot.h"
#include "Common/UnicodeString.h"
#include "Common/Vector.h"
#include "GameLogic/LivingWorldTurnObserver.h"

class Coord2D;
class LivingWorldLogic;
class LivingWorldPlayer;
class LivingWorldRegion;
class LivingWorldBattle;
class RenderObjClass;
class Vector3;

// The visitor that EnumeratePendingBattles (0x0020E7BD) calls for each pending battle until one returns false.
// Only slot 0 is recovered: the call site 0x0020E7CF calls [vtable+0] with the battle as its argument.
class PendingBattleVisitor {
public:
	virtual bool call(LivingWorldBattle *battle) = 0; // slot 0 (the call site 0x0020E7CF)
};

// The table at +0x8 of the manager; its region vector is at +0x2C. Its own name is not recovered.
struct RegionOwnershipTable {
	LivingWorldRegion *findRegionByID(int id);
	void rva0020E9A1();
	void rva0020F5B3();
	LivingWorldRegion *rva00210390(const AsciiString *name);

	AsciiString m_name;
	AsciiString m_regionBonusArmy;
	AsciiString m_regionBonusResource;
	AsciiString m_regionBonusLegendary;
	Int m_heroOnlyArmyCommandPoints;
	Int m_smallArmyCommandPoints;
	Int m_mediumArmyCommandPoints;
	unsigned char m_unk0x1C[0x2C - 0x1C];
	_STL::vector<LivingWorldRegion *> m_regions; // +0x2C
};
class LivingWorldRegionManager : public Snapshot, public LivingWorldTurnObserver
{
public:
	LivingWorldRegionManager(LivingWorldLogic *logic); // 0x0021042D
	virtual ~LivingWorldRegionManager(); // 0x00210B38
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);
	virtual void BeginTurn(Int, Int); // Observer slot 0, 0x0020EB07.
	virtual void OnTurnEnding(Int, Int); // Observer slot 1, 0x0020FB41.

	RegionOwnershipTable *m_table; // +0x8
	const _STL::vector<LivingWorldRegion *> *getRegions() const { return m_table ? &m_table->m_regions : NULL; }
	Int m_activeBattleKey;
	int m_selectedBattleKey; // +0x10 (getSelectedBattle 0x0020E6C0 looks it up in both lists)
	_STL::vector<LivingWorldBattle *> m_pendingBattles; // +0x14 (SelectPendingBattle 0x0020E794, findPendingBattleByID 0x0020E501)
	_STL::vector<LivingWorldBattle *> m_completedBattles; // +0x20 (findCompletedBattleByKey 0x0020E5FD)
	LivingWorldBattle *findPendingBattleByID(int id); // 0x0020E501: battle +0x30
	LivingWorldBattle *findPendingBattleByRegionID(int regionID); // 0x0020E53D: battle region +0x12C
	LivingWorldBattle *findPendingBattleByRegion(LivingWorldRegion *region); // 0x0020E57F: battle +0x24
	LivingWorldBattle *findPendingBattleByKey(int key); // 0x0020E5BB: battle +0x34, 0 for key 0
	LivingWorldBattle *findCompletedBattleByKey(int key); // 0x0020E5FD: the same over +0x20
	void SetActiveBattleID(int key, int mode);
	void rva0020E6AD();
	LivingWorldBattle *rva0020E6B7();
	LivingWorldBattle *getSelectedBattle(); // 0x0020E6C0: the +0x10 key, pending first
	bool rva0020E72A(LivingWorldPlayer *player);
	LivingWorldBattle *SelectPendingBattle(); // The first pending battle whose rva003F4831 is positive
	void rva0020E9F2();
	void rva0020EA22(int id);
	bool GetRegionCenterPoint(LivingWorldRegion *region, Coord2D *out);
	LivingWorldRegion *rva0020EAF6(int index); // (LivingWorldLogic::getBattleRegion 0x002B2B2D passes the battle region index)
	void rva0020EB41();
	void UpdateBattleMarkers();
	void rva0020ED8E(LivingWorldRegion *region, LivingWorldPlayer *player);
	UnicodeString rva0020EDD5(int bonusType);
	void rva0020EE29();
	void rva0020EE5C();
	void SetRegionReinforcements(Int regionIndex, Int a, Int b, Int c, Int d, Int e, Int f); // 0x0020EEC8
	bool rva0020E354(RenderObjClass *robj, const Vector3 &origin, const Vector3 &direction);
	void rva0020E374(LivingWorldRegion *region, bool active);
	int rva0020E384();
	int rva0020E3AD(int commandPoints);
	void rva0020E3D6(ObjectID id);
	int bfmeHasAny() const;
	bool rva0020E4C8();
	bool rva0060EF3E(int id);
	bool rva0020F27E(int regionID, Coord2D *out);
	void rva0020F2F1(LivingWorldRegion *region, LivingWorldPlayer *player);
	void rva0020F309(LivingWorldRegion *region, LivingWorldPlayer *player);
	RegionOwnershipTable *rva0020F442(const AsciiString &name);
	void rva0020F483();
	void rva0020F685();
	void rva0020F774();
	LivingWorldRegion *rva0020F9F6(const Vector3 *origin, const Vector3 *direction, LivingWorldRegion *hint);
	LivingWorldRegion *rva0020FAEA(float *pos, LivingWorldRegion *hint); // (LivingWorldArmy::getRegion 0x00318C32: the region at a position, given the last one)
	LivingWorldRegion *rva0020EEF4(int id); // (LivingWorldLogic::getRegionByID 0x002B2579 forwards a non-zero id)
	void EnumeratePendingBattles(PendingBattleVisitor &visitor) const;
	void EnumerateCompletedBattles(PendingBattleVisitor *visitor); // 0x0020E7E8: the completed battle list, stopping when the visitor returns false
	void rva002100E6(Xfer *xfer, _STL::vector<LivingWorldBattle *> *battles);
	void rva002101C6(Xfer *xfer);
	LivingWorldRegion *rva002104B6(const AsciiString *name);

private:
	Int m_unk0x2C;
	Int m_nextBattleKey;
	_STL::vector<RegionOwnershipTable *> m_campaigns;
};

typedef char RegionOwnershipTableSize[(sizeof(RegionOwnershipTable) == 0x38) ? 1 : -1];
typedef char LivingWorldRegionManagerSize[(sizeof(LivingWorldRegionManager) == 0x40) ? 1 : -1];
