#pragma once
#ifndef BFME2_LIVINGWORLDPLAYER_H
#define BFME2_LIVINGWORLDPLAYER_H

#include "Common/AsciiString.h"
#include "Common/UpgradeMaskType.h"
#include "Common/RGBColor.h"
#include "Common/Vector.h"
#include "GameLogic/LivingWorldScoreKeeper.h"

// One revival-unit record: 0xD8 bytes, the id at +0xAC. Its name is not recovered.
struct RevivalUnitRecord
{
	unsigned char m_unk0x00[0xAC];
	int m_id;				// +0xAC
	unsigned char m_unk0xB0[0xD4 - 0xB0];
	AsciiString m_name;			// +0xD4 (compared by 0x002E199E)
};

// The per-player command point limits the player's template supplies.
struct LivingWorldPlayerTemplate
{
	unsigned char m_unk0x00[0x08];
	int m_commandPointCapBase;		// +0x08
	int m_commandPointCapMax;		// +0x0C
	int m_commandPointBase;			// +0x10
	int m_commandPointMax;			// +0x14
	unsigned char m_unknownBeforePortrait[0x18];
	AsciiString m_armyPortrait;
};

class LivingWorldArmy;
class LivingWorldRegion;
class ThingTemplate;
class UpgradeTemplate;
class SpawnArmy;
class Image;

namespace StrategicInGameUI {
	const Image *GetSelectionPortrait(LivingWorldArmy *army);
}

class LivingWorldPlayer
{
public:
	void AddUpgrade(UpgradeTemplate *upgrade, bool persistentOnly);
	int rva002E0C2B();	// 0x002E0C2B: the player's money-scaling level in percent (Player::ScaleMoney 0x002A9E36)
	void RemoveUpgrade(UpgradeTemplate *upgrade);
	void RemoveRevivalUnit(int id);				// 0x002E2225: erase the revival record carrying the id (0 means none)
	bool rva002E12F3(int id);				// 0x002E12F3: true when a revival record carries the id
	void SetColorIndex(int index);			// 0x002E0F91
	int GetNumRegionsOwned();				// 0x002E1001: regions whose owner id is this player's id
	Int getColorARGB() const;				// the +0x190 colour, fully opaque
	Int getBannerColorARGB() const;			// the +0x19C banner colour, fully opaque
	int rva002E199E(const ThingTemplate *unitTemplate);
	bool isHuman() const;
	bool isAIPlayer() const;
	bool isEliminated() const;
	void setConflictResolveType(int type);
	int getStrategicTransitionState() const;
	void setStrategicTransitionState(int state);
	int getTacticalTransitionState() const;
	void setTacticalTransitionState(int state);
	void setOrdersSubmitted(int submitted);
	int hasSubmittedOrders() const;
	bool rva0020E301(int playerID);
	bool rva0020E312(const LivingWorldPlayer *other) const;	// 0x0020E312: the negation of rva002E071E
	bool rva002E0687() const;				// 0x002E0687: whether this is the campaign's local player
	bool rva002E071E(const LivingWorldPlayer *other) const;	// 0x002E071E
	int rva002E0BC0(int playerID);			// 0x002E0BC0
	int getCommandPoints() const;				// the template's base plus the +0x290 bonus, capped at the template's maximum
	int getCommandPointCap() const;			// the template's cap base plus the +0x294 and +0x260 bonuses, capped at the template's cap maximum
	void MarkUnitsForUpgrades(LivingWorldRegion *region);
	bool rva002E0AEA();					// true when one of m_armies reports its byte flag
	bool hasArmyInRegion(LivingWorldRegion *region);	// whether one of m_armies stands in the region
	bool rva002E0B30();					// 0x002E0B30 (LivingWorldLogic::rva002B4B83 calls it for each player)
	_STL::vector<LivingWorldArmy *> &getArmies();
	LivingWorldArmy *findArmy(int id);			// 0x002E0A9F: the m_armies entry whose +0x20 id matches (LivingWorldLogic::findPlayerArmy 0x002B488E asks each player)
	void removeArmy(LivingWorldArmy *army);		// 0x002E10BD: erase it from m_armies, then GameLogic::rva0023D007(army +0x78)
	int getArmyCommandPoints();				// the command points of every army in m_armies, summed
	void addCommandPointBonus(int amount);		// 0x002E07AC: adds to the +0x290 bonus
	void addCommandPointCap(int amount);			// 0x002E07B9: adds to the +0x294 bonus
	int getUsedCommandPoints();				// the queued spawn cost plus getArmyCommandPoints
	void OnUnitQueued(SpawnArmy *army);
	void OnUnitDequeued(SpawnArmy *army);
	void rva002E10BD(LivingWorldArmy *army);		// 0x002E10BD (LivingWorldLogic::destroyArmy 0x002B5B55 passes the army being destroyed)
	void deleteArmies();					// removes each army's summary from the game logic, deletes the armies

private:
	unsigned char m_unk0x00[0x14];				// +0x00 not yet recovered
	int m_id;						// +0x14 (the player id)
	friend class LivingWorldLogic;
	friend class LivingWorldArmy;
	friend const Image *StrategicInGameUI::GetSelectionPortrait(LivingWorldArmy *army);
	friend class LivingWorldBattle;
	friend class LivingWorldRegion;
	friend class RegionAwardDispute;
	friend int getPlayerColor();
	unsigned char m_unk0x18[0x20 - 0x18];		// +0x18 not yet recovered
	AsciiString m_name;					// +0x20: LivingWorldLogic::findPlayer(const AsciiString &) 0x002B6AEC compares it
	unsigned char m_unk0x24[0x2C - 0x24];		// +0x24 not yet recovered
	AsciiString m_capitalRegionName;			// +0x2C: the region whose loss eliminates the player
	unsigned char m_unk0x30[0x34 - 0x30];		// +0x30 not yet recovered
	int m_team;						// +0x34: the key LivingWorldLogic collects into a set (0x002B693F, 0x002B69A6)
	unsigned char m_unk0x38[0x40 - 0x38];		// +0x38 not yet recovered
	const LivingWorldPlayerTemplate *m_template;		// +0x40
	int m_kind;						// +0x44: 0 for a human player (LivingWorldLogic::getNumHumanPlayers 0x002B5256 counts those)
	unsigned char m_unk0x48[0x180 - 0x48];		// +0x48 not yet recovered
	int m_colorIndex;					// +0x180: the multiplayer colour list index (-1 when unset)
	RGBColor m_mapColor;					// +0x184: the colour entry's Living World colour
	RGBColor m_color;					// +0x190: the colour entry's RGB colour
	RGBColor m_bannerColor;				// +0x19C: the colour entry's Living World banner colour
	_STL::vector<RevivalUnitRecord> m_revivalUnits;		// +0x1A8
	unsigned char m_unk0x1B4[0x1B8 - 0x1B4];		// +0x1B4 not yet recovered
	_STL::vector<LivingWorldArmy *> m_armies;		// +0x1B8 (findArmy 0x002E0A9F, rva002E0B30 0x002E0B30, removeArmy 0x002E10BD)
	unsigned char m_unk0x1C4[0x1D8 - 0x1C4];		// +0x1C4 not yet recovered
	// The constructor clears all 0x80 bytes, and AddUpgrade indexes by UpgradeTemplate::getMaskIndex.
	UpgradeMaskType m_upgradeMask;
	unsigned char m_unk0x258[0x25C - 0x258];
	int m_moneyLevel;					// +0x25C: percent (rva002E0C2B clamps it)
	int m_commandPointCapBonus;				// +0x260
	unsigned char m_unk0x264[0x290 - 0x264];
	int m_commandPointBonus;				// +0x290
	int m_commandPointCap;				// +0x294
	int m_queuedUnitCost;					// +0x298: the queued spawn armies' cost (OnUnitQueued adds, OnUnitDequeued subtracts, floored at 0)
	unsigned char m_unk0x29C[0x2B4 - 0x29C];
	int m_conflictResolveType;				// a human player's choice for the battle at hand (GetConflictResolveType returns it)
	unsigned char m_unk0x2B8[0x2BC - 0x2B8];
	int m_tacticalTransitionState;			// 1 once the player's switch to the real-time battle is done
	int m_strategicTransitionState;			// 1 once the player's switch back to the campaign map is done
	int m_unk0x2C4;
public:
	// Player::accumulateRTSBattleStatsIntoLivingWorldScoreKeeper folds the battle's score into it.
	LivingWorldScoreKeeper m_scoreKeeper;		// +0x2C8
private:
	unsigned char m_unk0x2CC[0x3C4 - 0x2CC];
	// getNumHumanPlayers includes eliminated players only when requested.
	bool m_isEliminated;
};

#endif
