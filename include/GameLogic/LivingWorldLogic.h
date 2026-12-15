// LivingWorldLogic.h: the War of the Ring (living world) game logic subsystem. SIZE 0x17C.
#pragma once

#include <list>
#include <map>
#include <set>
#include <stddef.h>
#include <vector>

#include "Apt/AptRef.h"
#include "Common/Coord2D.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"
#include "Common/UnicodeString.h"

class ArmySummaryEntry;
class DelayedEventModule;
class LivingWorldArmy;
class LivingWorldMessage;
struct LivingWorldMovieBeacon;
class LivingWorldBattle;
class LivingWorldPlayer;
class LivingWorldRegion;
class LivingWorldBuilding;
class LivingWorldBuildingTemplate;
class LivingWorldRegionManager;
class RegionAwardDispute;

// A region victory held back until the turn resolves: who won it, which region and the award flags.
struct DelayedRegionVictory
{
	LivingWorldPlayer *player;	// saved as the player's id
	int regionID;
	unsigned int flags;
};

// One finished campaign act as the campaign review lists it: its name, the score it earned and the victory level
// (2 for the best result, 1 for the next, the constructor's 3 until the act is decided).
struct CampaignActResult
{
	UnicodeString m_name;
	Int m_score;
	Int m_victoryLevel;
	CampaignActResult() : m_score(0), m_victoryLevel(3) {}
};

// The constructor initializes SubsystemInterface, then Snapshot at +0xC.
class LivingWorldLogic : public SubsystemInterface, public Snapshot
{
public:
	LivingWorldLogic();
	virtual ~LivingWorldLogic();
	virtual void init();
	virtual void reset();
	virtual void update();

	virtual void loadPostProcess();
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

	// Collect unique team keys for either the active players or all players.
	void collectActiveTeams(_STL::set<int> *teams);
	void collectTeams(_STL::set<int> *teams);
	unsigned int getNumActiveTeams();
	unsigned int getNumTeams();
	void ValidatePlayers();
	void xferPlayerList(Xfer *xfer, _STL::vector<LivingWorldPlayer *> *players);
	bool isSelectionLocked() const;
	Int getRankLevelLimit();			// the initial maximum ring level while selection is locked or outside the campaign rules, else the game logic's limit
	bool rva0051AEEF() const;
	int rva002B2B66();
	void rva002B2955(int regionID, int reinforcements, int arg3, int arg4, int arg5, int arg6, int arg7);
	void rva002B894D(int team);
	void rva002B8984(int team);
	int rva002B3166();	// pre-increments the build plot id counter and returns it
	bool rva002B3669();
	bool rva002B4B83();
	bool rva002B4B3D();
	bool rva002B3288();
	Int rva002B479F();	// 0x002B479F: the current campaign's StartingCashRTS
	Int getStartingMoney();	// 0x002B47B1: the current campaign's StartingCashRTSWithFort
	LivingWorldPlayer *findPlayer(int id, unsigned int *index);
	LivingWorldPlayer *findPlayer(const AsciiString &name, unsigned int *index);
	LivingWorldPlayer *GetPlayerAtIndex(int index);
	void RemovePlayer(LivingWorldPlayer *player);
	void removePlayerByID(int id);
	LivingWorldRegion *getBattleRegion();
	void updateBattleMarkers();
	void requestEndGame(int arg);
	void hideEndGame();
	LivingWorldBuilding *getBuildingByID(int id);
	void buildOnFreePlot(const LivingWorldBuildingTemplate *buildingTemplate, LivingWorldRegion *region, LivingWorldPlayer *player);	// only in a region the player owns
	LivingWorldArmy *findPlayerArmy(int id);
	LivingWorldArmy *findCityArmy(int id);
	LivingWorldArmy *findArmy(int id);
	LivingWorldArmy *rva002B4948(LivingWorldPlayer *owner, LivingWorldRegion *region, LivingWorldArmy *exclude);
	void scheduleNullable(LivingWorldRegion *region, LivingWorldPlayer *player);
	bool hasUnresolvedDisputeFor(const LivingWorldPlayer *player);
	int getNumHumanPlayers(bool includeEliminated);
	void setLocalPlayer(LivingWorldPlayer *player);
	void cycleLocalPlayer();
	bool rva002B5A5F(LivingWorldArmy *army);
	void refreshLocalArmies();
	void destroyArmy(LivingWorldArmy *army);
	void processArmyDestroyList();
	bool IsCurrentTurnPhaseFinished();
	bool rva002B3740();
	int rva002B4DE2();
	int rva002B5C1D();
	bool AdvanceTurnPhase();
	void rva002B2A0A();
	void GameLogic_tacticalBattleComplete();
	void AutoMarkUnitsForUpgrades();
	void rva002B2BEC(LivingWorldPlayer *player); // Shows the player's capital region
	void rva002B3B66();
	void rva002B3D0E();
	void rva002B7BFB();
	bool WillPlayerBeEliminatedIfHeOrSheLosesThisRegion(int playerID, int regionID);

	// Turn phase work.
	Bool hasNoPlayers();
	Bool getAlliesShareControl() const;
	Bool isCampaignAdvancePending() const;
	void setCampaignAdvancePending(Bool pending);
	Bool hasQueuedMessages() const;
	void destroyArmyByID(Int id);
	Bool isMessageModal();				// the message on screen holds the turn
	AptRef<LivingWorldMessage> peekMessage();		// the first queued message, null when none waits
	Bool isMovementPhaseIdle();			// a movement phase with no message showing or queued
	Bool localRetreatsResolved();			// the same for the local player's retreating armies
	Bool IsLocalPlayerAllowedToEndPhase();
	Bool requestEndPhase();				// sends MSG_LW_DONE_PHASE for the local player when it may end the phase

	// The planning phase's time limit.
	Int getPhaseTimeLimitFrames();
	UnsignedInt getPhaseTimeLimitSeconds();
	Int GetTimeAllowedForCurrentPhaseInFrames();		// what is left of the limit
	UnsignedInt getPhaseSecondsLeft();

	// A player's move order: in the order phases, an army outside any region goes straight to the target; one
	// inside a region must be allowed to enter it, is halted, and then moves when the target is another region.
	void moveArmy(LivingWorldArmy *army, LivingWorldRegion *region, Coord2D position, Int flags);
	void armyMoveRequest(LivingWorldArmy *army, LivingWorldRegion *region, const Coord2D *position, Int flags);
	Coord2D AdjustArmyMoveTargetPos(LivingWorldRegion *region, const Coord2D *position);
	void moveArmyToRegion(LivingWorldArmy *army, LivingWorldRegion *region, Int flags);	// to the region's centre point
	void moveArmyToPosition(LivingWorldArmy *army, const Coord2D *position, Int flags);	// to the region under the position
	Int rva002B2B5B(Int commandPoints);
	void rva002B2964(ObjectID id);
	void rva002B386A(AsciiString *label);		// the text label of the campaign's side, good or evil
	Bool rva002B25BF(Int id);
	Bool rva002B2BAA();
	Int GetTimeRemainingForCurrentPhaseInFrames();	// 1 once a timed phase has used up its limit, else 0
	void deleteQueuedDelayedEvents();
	RegionAwardDispute *findRegionAwardDispute(Int key);

	// Moving summary entries between two armies of one owner, allowed in the first phase of a turn.
	Bool canExchangeArmyMembers(LivingWorldArmy *army, LivingWorldArmy *destination);
	Bool CanMoveArmyMember(LivingWorldArmy *army, ArmySummaryEntry *entry, LivingWorldArmy *destination);
	Bool CanMoveArmyMember_internal(LivingWorldArmy *army, ArmySummaryEntry *entry, LivingWorldArmy *destination, bool checkSpace);
	Bool CanMoveArmyMembers(LivingWorldArmy *army, const _STL::vector<Int> &entryIDs, LivingWorldArmy *destination);
	Bool CanMoveArmyMembers_internal(LivingWorldArmy *army, const _STL::vector<Int> &entryIDs, LivingWorldArmy *destination, Int *count);

	// The local player's transitions between the campaign map and a real-time battle: with other humans in the
	// game each reports once, otherwise the report goes out at once.
	void reportTacticalTransitionComplete();
	void reportStrategicTransitionComplete();

	// A battle's chosen resolution: auto-resolve or a real-time battle; the humans' choices are cleared first.
	void resolveBattle(UnsignedInt method, LivingWorldBattle *battle);
	void StartAutoResolveBattle(LivingWorldBattle *battle);
	Bool rva002B89E1(LivingWorldBattle *battle);

	void advanceMessages();		// drops a non-modal message on screen and shows the next queued one
	void rva002B5BBA();

	// A player takes a region it does not own: the region becomes the battle region while the manager hands it over.
	void conquerRegion(LivingWorldRegion *region, LivingWorldPlayer *player);
	void finishConquest(LivingWorldRegion *region, LivingWorldPlayer *player, Bool quiet);
	Bool canArmyEnterRegion(LivingWorldArmy *army, LivingWorldRegion *region);
	Bool canOrderArmy(LivingWorldArmy *army);
	void haltArmy(LivingWorldArmy *army, Int flags);	// an army we may order stops where it is
	Bool hasUnresolvedDisputes() const;
	DelayedEventModule *findDelayedEvent(Int type);
	Bool hasDelayedEventOfType(Int typeMask);		// a running delayed event's type bit is in the mask

	// Campaign movie beacons: playing one removes it.
	LivingWorldMovieBeacon *findMovieBeacon(Int id) const;
	LivingWorldMovieBeacon *findMovieBeacon(const AsciiString &eventName);
	void removeMovieBeacon(LivingWorldMovieBeacon *beacon);
	void removeMovieBeacon(const AsciiString &eventName);
	void playMovieBeacon(LivingWorldMovieBeacon *beacon);

	// Fresh ids for the objects the campaign creates; each counter is saved with the logic.
	Int allocateArmyID();
	Int allocateBuildingID();
	Int allocateSpawnArmyID();
	int bump();	// pre-increments the player id counter and returns it

	// Empty the containers the logic owns.
	void deleteCityArmies();
	void clearArmies();
	void deleteDelayedEvents();

	// Save games.
	void xferCampaignState(Xfer *xfer);			// the turn state, players, armies, delayed victories and disputes (version 7)
	void XferPlayers(Xfer *xfer);
	void xferArmyIDs(Xfer *xfer, _STL::vector<LivingWorldArmy *> *armies);	// the armies as ids, found again on load
	void XferDelayedRegionVictories(Xfer *xfer);		// each held victory as player id, region id and flags
	void xferRegionAwardDisputes(Xfer *xfer);		// the disputes keyed by region id; loading replaces them

	void stopAlertTimer();
	void startAlertTimer();
	void AutoResolveBattle(LivingWorldBattle *battle);

	unsigned char m_unk0x10[0x8C - 0x10]; // Includes the observer state and its embedded records.
	_STL::vector<LivingWorldPlayer *> m_players;				// +0x8C
	LivingWorldPlayer *m_localPlayer;						// +0x98
	Int m_nextArmyID;								// +0x9C
	Int m_nextBuildingID;								// +0xA0
	Int m_nextBuildPlotID;								// +0xA4
	Int m_nextSpawnArmyID;								// +0xA8
	Int m_nextPlayerID;								// +0xAC, -1 before the first player
	LivingWorldRegionManager *m_regionManager;					// +0xB0, the constructor allocates this manager
	bool m_flagB4;									// +0xB4: a War of the Ring game is running
	bool m_flagB5;									// +0xB5
	bool m_flagB6;									// +0xB6
	int m_battleRegionIndex;							// +0xB8
	_STL::vector<LivingWorldMovieBeacon *> m_movieBeacons;				// +0xBC
	Bool m_campaignAdvancePending;							// +0xC8
	Bool m_hasCampaignState;							// +0xC9: saved with the game
	_STL::vector<DelayedEventModule *> m_delayedEvents;				// +0xCC
	_STL::vector<DelayedEventModule *> m_queuedDelayedEvents;			// +0xD8
	Int m_alertSoundDelay;								// +0xE4
	Bool m_alertTimerActive;							// +0xE8
	Bool m_lastConquestScriptless;							// +0xE9, the last captured region ran no act script
	int m_unk0xEC;									// +0xEC the difficulty, saved through XferGameDifficulty (LANAPI::OnWOTRGameStart clears it)
	_STL::list<CampaignActResult> m_actResults;					// +0xF0
	int m_turnPhase;								// +0xF4
	int m_previousTurnPhase;							// +0xF8, -1 before the first transition
	int m_turn;									// +0xFC
	unsigned int m_frame;								// +0x100
	unsigned int m_phaseStartFrame;							// +0x104
	Bool m_localPlayerHasBattles;							// +0x108
	Bool m_localPlayerHasDisputes;							// +0x109
	Bool m_endPhaseRequested;							// +0x10A
	Bool m_alliesShareControl;							// +0x10B
	_STL::vector<LivingWorldArmy *> m_armies;					// +0x10C
	_STL::vector<LivingWorldArmy *> m_armyDestroyList;				// +0x118
	_STL::vector<LivingWorldArmy *> m_cityArmies;					// +0x124
	_STL::map<int, RegionAwardDispute *> m_regionAwardDisputes;			// +0x130
	unsigned char m_unk0x13C[0x148 - 0x13C];					// +0x13C the generic spawn armies' users, not recovered here
	_STL::vector<DelayedRegionVictory> m_delayedRegionVictories;			// +0x148
	_STL::vector<AptRef<LivingWorldMessage> > m_messages;				// +0x154
	AptRef<LivingWorldMessage> m_currentMessage;					// +0x160
	UnsignedInt m_gameOverExitFrame;						// +0x164
	Bool m_gameOver;								// +0x168
	Bool m_alertTimerWaiting;							// +0x169
	Int m_alertTimerFrames;								// +0x16C
	Int m_unusedCount;								// +0x170, only the constructor writes it
	Bool m_exitRequested;								// +0x174
	Bool m_leavingGame;								// +0x175
	Bool m_soloWarningSent;								// +0x176
	Bool m_allyWarningSent;								// +0x177
	unsigned char m_unk0x178[0x17C - 0x178];					// +0x178 the auto-resolve session cell, not recovered here
private:
	void CheckTurnPhaseTransitions();
};

typedef char LivingWorldLogicSizeCheck[sizeof(LivingWorldLogic) == 0x17C ? 1 : -1];

extern LivingWorldLogic *TheLivingWorldLogic;
typedef char LivingWorldLogicPlayersOffset[offsetof(LivingWorldLogic, m_players) == 0x8C ? 1 : -1];
typedef char LivingWorldLogicTurnOffset[offsetof(LivingWorldLogic, m_turn) == 0xFC ? 1 : -1];
typedef char LivingWorldLogicMessagesOffset[offsetof(LivingWorldLogic, m_messages) == 0x154 ? 1 : -1];
