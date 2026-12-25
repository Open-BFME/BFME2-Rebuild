// LivingWorldRegion.h: one region of the War of the Ring map. The layout is partly recovered; the rest is unnamed padding.
// A Snapshot-derived class of SIZE 0x1B4. The plot vector at +0x170 holds pointers to plot records (the count of those whose
// int at +0x20 is zero is rva003F1053); the region's two placement lists sit at +0x180 and +0x18C. The three strings at
// +0x120..+0x128 name the region's fortress: its portrait image and the text keys of its display name and description.
// Not recovered: the 0x10-byte listener base at +0x04 and the 0x118-byte definition at +0x14.
#pragma once
#ifndef BFME2_LIVINGWORLDREGION_H
#define BFME2_LIVINGWORLDREGION_H

#include "Common/AsciiString.h"
#include "Common/Coord2D.h"
#include "Common/Snapshot.h"
#include "Common/Vector.h"
#include "GameLogic/LivingWorldBuildPlot.h"
#include "GameLogic/LivingWorldRegionConnection.h"

class Xfer;
class GameSlot;
class Image;
class INI;
class LivingWorldArmy;
class LivingWorldBuilding;
class LivingWorldBuildingTemplate;
class LivingWorldPlayer;
class LivingWorldRegionManager;
class SpawnArmy;
class UnicodeString;
class UpgradeTemplate;

// A 12-byte placement list of per-slot army pointer vectors.
struct PlacementRange
{
	_STL::vector<_STL::vector<LivingWorldArmy *> > m_slots;
};

// The argument of 0x003F0FA3: a record whose AsciiString at +0x18 selects the list.
struct PlacementRequest
{
	unsigned char m_unk0x00[0x18];
	AsciiString m_name;					// +0x18
};

class LivingWorldRegion : public Snapshot
{
public:
	struct ModuleData
	{
		struct BuildingRestriction
		{
			Bool appliesToType(Int buildingType);
			Bool appliesToTemplate(const LivingWorldBuildingTemplate *buildingTemplate);

			_STL::vector<Int> m_buildingTypes;
			Int m_numberAllowed;
		};

		Int getBuildingLimit(Int buildingType);

		AsciiString m_unk0x00;
		AsciiString m_unk0x04;
		unsigned char m_unk0x08[0x24 - 0x08];
		AsciiString m_unk0x24;
		AsciiString m_displayName;
		unsigned char m_unk0x2C[0x48 - 0x2C];
		Int m_unk0x48;
		_STL::vector<LivingWorldRegionConnection> m_connections;
		unsigned char m_unk0x58[0x5C - 0x58];
		AsciiString m_portrait;
		_STL::vector<Coord2D> m_armyPlacementPositions;
		Coord2D m_centerPoint;
		unsigned char m_unk0x74;
		bool m_hasCenterPoint;
		unsigned char m_unk0x76[0x94 - 0x76];
		bool m_endOfCampaign;
		bool m_mapIsCampaignMap;
		bool m_loseCampaignIfLoseMap;
		bool m_hasUiPopupPoint;
		unsigned char m_unk0x98[0x9C - 0x98];
		Coord2D m_uiPopupPoint;
		unsigned char m_unk0xA4[0xA8 - 0xA4];
		_STL::vector<UpgradeTemplate *> m_tempUpgrades;
		_STL::vector<UpgradeTemplate *> m_permanentUpgrades;
		_STL::vector<UpgradeTemplate *> m_removeUpgrades;
		AsciiString m_startingOwner;
		unsigned char m_unk0xD0[0xDC - 0xD0];
		_STL::vector<Coord2D> m_garrisonPlacementPositions;
		_STL::vector<Coord2D> m_unk0xE8;
		Int m_friendlyCPLimit;
		Int m_enemyCPLimit;
		_STL::vector<BuildingRestriction *> m_unk0xFC;
		Bool m_isFortress;
		unsigned char m_unk0x109[0x10C - 0x109];
		AsciiString m_fortressPortrait;
		AsciiString m_fortressDisplayName;
		AsciiString m_fortressDisplayDescription;
	};

	virtual ~LivingWorldRegion();				// (deleting 0x003F36EC)
	virtual void loadPostProcess();
	virtual char const *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);			// 0x003F3BFF

	Bool IsOwnedByTeam(Int teamID) const;
	Bool rva003F0201(SpawnArmy *unit) const;
	Bool CanSpawnUnitWithinCPLimit(SpawnArmy *unit) const;
	Bool rva003F02E4();
	Bool rva003F0336(const LivingWorldPlayer *other);
	Int rva003F036E();
	const Image *findPortraitImage();
	const Image *getPortraitImage();
	UnicodeString rva003F03C9();
	UnicodeString getDisplayName();
	const Image *GetFortressPortrait();
	UnicodeString GetFortressDisplayName();
	UnicodeString GetFortressDisplayDescription();

	void rva003EFDDB(Int playerID, GameSlot *slot);
	void rva003EFE63();
	void rva003EFE72(LivingWorldBuildPlot *plot, const LivingWorldBuildingTemplate *buildingTemplate);
	void rva003F012F();
	void rva003F02D1(const LivingWorldPlayer *player, GameSlot *slot);
	void rva003EFDF5(Bool flag);
	void rva003F055A();
	LivingWorldBuildPlot *rva003F0588();
	Int rva003F05CE();
	Int rva003F0614(Int buildingType) const;
	Int rva003F066B(Int buildingType) const;
	Int rva003F06C2(Int buildingType) const;
	LivingWorldBuilding *GetBuildingByIndex(Int index) const;
	void rva003F076D();
	Bool rva003F07CE();
	Bool CanBuildBuilding(LivingWorldBuildPlot *plot, Int *reason);
	LivingWorldBuildPlot *findBuildPlotByBuildingID(Int buildingID);
	LivingWorldBuildPlot *rva003F088C(Int id) const;
	LivingWorldBuilding *findBuildingByID(Int buildingID);
	Bool DebugValidatePlacementSpot(const Coord2D &position, Coord2D *out, const char *type);
	void checkMapFile();
	Bool getArmyPlacementSpot(Int index, Coord2D *out);
	void GetGarrisonArmyPlacementSpot(Coord2D *out);
	void rva003F1044(Int turn, Int phase);
	int rva003F1053();					// Plots whose +0x20 is zero
	void rva003F0F48(PlacementRange *list, void *request);
	void rva003F1AB9(Int a, Int b, Int c, Int d, Int e, Int f);	// 0x003F1AB9: the six reinforcement values SetRegionReinforcements forwards
	void rva003F1CA2(LivingWorldBuildPlot *plot, Bool flag);
	void rva003F1CFE(Int buildingID, Bool flag);
	void rva003F0FA3(void *request);			// Picks the list by the request's name
	void rva003F209C();
	void rva003F20B0();
	bool hasCenterPoint() const;
	bool hasUiPopupPoint() const;
	Coord2D rva0020E47C() const;
	Coord2D rva0020E493() const;
	UnicodeString rva0020E89C();
	LivingWorldBuildPlot *rva003F083A(int id);
	LivingWorldRegion *rva003F08D7(int id);
	void rva003F15A1(ObjectID id);
	void rva003F2106();
	void rva003F1AFF(Int newOwner);
	void rva003F20E5(Int turn, Int phase);
	void rva003F2A8C(Int newOwner);
	void rva003F2F24();
	void SetupRegionOwnership();
	void rva003F3708(Int destRegionID);
	void rva003F3B4F();
	void rva003F3F27();
	void rva003F3F03(INI *ini);

public:
	const ModuleData &getModuleData() const { return m_data; }
	ModuleData &getModuleData() { return m_data; }

private:
	Int getCommandPointLimit(LivingWorldPlayer *owner) const;
	Int getUsedCommandPoints(LivingWorldPlayer *owner) const;

	unsigned char m_unk0x04[0x14 - 0x04];
	ModuleData m_data;
public:
	int m_regionID;					// +0x12C (LivingWorldRegionManager::findPendingBattleByRegionID 0x0020E53D compares it)
	LivingWorldRegionManager *m_regionManager;
	Int m_unk0x134;
	Int m_unk0x138;
	int m_ownerPlayerID;					// +0x13C (GetNumRegionsOwned 0x002E1001 compares it to the player ID)
private:
	unsigned char m_unk0x140[0x164 - 0x140];
	_STL::vector<ParticleSystemID> m_unk0x164;
	_STL::vector<LivingWorldBuildPlot *> m_plots;		// +0x170
	LivingWorldBuildPlot *m_activePlot;
	PlacementRange m_placementsA;				// +0x180
	PlacementRange m_placementsB;				// +0x18C
	unsigned char m_unk0x198[0x19C - 0x198];
	const Image *m_cachedPortrait;
	unsigned char m_unk0x1A0[0x1A2 - 0x1A0];
	Bool m_flag1A2;
	Bool m_builtThisTurn;
	Bool m_unk0x1A4;
	_STL::vector<LivingWorldRegionConnection> m_activeConnections;
};

typedef char LivingWorldRegionModuleDataSize[(sizeof(LivingWorldRegion::ModuleData) == 0x118) ? 1 : -1];
typedef char LivingWorldRegionSize[(sizeof(LivingWorldRegion) == 0x1B4) ? 1 : -1];

#endif
