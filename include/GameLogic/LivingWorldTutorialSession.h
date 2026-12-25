// LivingWorldTutorial: the World at War tutorial's scripted phases.
#pragma once
#ifndef BFME2_LIVINGWORLDTUTORIALSESSION_H
#define BFME2_LIVINGWORLDTUTORIALSESSION_H

#include "Apt/AptRef.h"
#include "Common/AsciiString.h"
#include "Common/GameAudio.h"
#include "Common/GameType.h"
#include "Common/UnicodeString.h"
#include "Common/Vector.h"

class ArmySummaryEntry;
class LivingWorldArmy;
class LivingWorldBattle;
class LivingWorldBuilding;
class LivingWorldBuildPlot;
class LivingWorldRegion;
class SpawnArmyNugget;

namespace LivingWorldTutorial
{
	class Tutorial;
	class TutorialListener;

	// Each layer of the tutorial asks the next one which actions are available.
	class ActionRules
	{
	public:
		virtual ~ActionRules();
		virtual Bool canSelectArmy(LivingWorldArmy *army);
		virtual Bool canDisbandArmyMember(ArmySummaryEntry *entry);
		virtual Bool canExchangeArmyMembers(LivingWorldArmy *army, LivingWorldArmy *destination);
		virtual Bool canArmyEnterRegion(LivingWorldArmy *army, LivingWorldRegion *region);
		virtual Bool canCancelMove(LivingWorldArmy *army);
		virtual Bool canSelectBuildPlot(LivingWorldBuildPlot *plot);
		virtual Bool canSelectBuilding(LivingWorldBuilding *building);
		virtual Bool canCancelConstruction(LivingWorldBuildPlot *plot);
		virtual Bool canBuildUnit(SpawnArmyNugget *nugget, Int unitID);
		virtual Bool canQueueUnit(SpawnArmyNugget *nugget, Int unitID);
		virtual Bool canRemoveQueuedUnit(SpawnArmyNugget *nugget, Int index);
		virtual Bool canSelectBattle(LivingWorldBattle *battle);
		virtual Bool shouldEndTutorial();
		virtual Int getResolutionOptions(LivingWorldBattle *battle);
	};
}

class LivingWorldTutorialTask : public AptRefTarget, public LivingWorldTutorial::ActionRules
{
public:
	virtual Bool isComplete() = 0;

private:
	UnicodeString m_text;
	LivingWorldTutorial::Tutorial *m_tutorial;
};

typedef char LivingWorldTutorialTaskSize[sizeof(LivingWorldTutorialTask) == 0x14 ? 1 : -1];

namespace LivingWorldTutorial
{
	class SessionTask : public ActionRules
	{
	public:
		void create();
		Bool isComplete();
		virtual Bool canSelectArmy(LivingWorldArmy *army);
		virtual Bool canDisbandArmyMember(ArmySummaryEntry *entry);
		virtual Bool canExchangeArmyMembers(LivingWorldArmy *army, LivingWorldArmy *destination);
		virtual Bool canArmyEnterRegion(LivingWorldArmy *army, LivingWorldRegion *region);
		virtual Bool canCancelMove(LivingWorldArmy *army);
		virtual Bool canSelectBuildPlot(LivingWorldBuildPlot *plot);
		virtual Bool canSelectBuilding(LivingWorldBuilding *building);
		virtual Bool canCancelConstruction(LivingWorldBuildPlot *plot);
		virtual Bool canBuildUnit(SpawnArmyNugget *nugget, Int unitID);
		virtual Bool canQueueUnit(SpawnArmyNugget *nugget, Int unitID);
		virtual Bool canRemoveQueuedUnit(SpawnArmyNugget *nugget, Int index);
		virtual Bool canSelectBattle(LivingWorldBattle *battle);
		virtual Bool shouldEndTutorial();
		virtual Int getResolutionOptions(LivingWorldBattle *battle);

	private:
		enum TaskType
		{
			END_PHASE, ZOOM_SCROLL, BUILD_BARRACKS, TRAIN_UNIT, MERGE_GARRISON,
			MOVE_HERO_ARMY_TO_REGION, OPEN_DETAILS_PANEL, SELECT_BATTLE,
			ENABLE_AUTO_RESOLVE_BUTTON_AND_WAIT_FOR_COMPLETION, RETREAT_ARMIES,
			SCRIPTED_ARMY_MOVE, SCRIPTED_DELAY, END_TUTORIAL, INVALID_TASK
		};

		Tutorial *m_tutorial;
		TaskType m_type;
		_STL::vector<AsciiString> m_params;
		AsciiString m_text;
		AptRef<LivingWorldTutorialTask> m_activeTask;
	};

	class PhaseSession : public ActionRules
	{
	public:
		void createTaskAfterAudio();
		void update();
		bool isAudioPlaying();
		bool hasActiveTask();
		unsigned char isComplete();
		virtual Bool canSelectArmy(LivingWorldArmy *army);
		virtual Bool canDisbandArmyMember(ArmySummaryEntry *entry);
		virtual Bool canExchangeArmyMembers(LivingWorldArmy *army, LivingWorldArmy *destination);
		virtual Bool canArmyEnterRegion(LivingWorldArmy *army, LivingWorldRegion *region);
		virtual Bool canCancelMove(LivingWorldArmy *army);
		virtual Bool canSelectBuildPlot(LivingWorldBuildPlot *plot);
		virtual Bool canSelectBuilding(LivingWorldBuilding *building);
		virtual Bool canCancelConstruction(LivingWorldBuildPlot *plot);
		virtual Bool canBuildUnit(SpawnArmyNugget *nugget, Int unitID);
		virtual Bool canQueueUnit(SpawnArmyNugget *nugget, Int unitID);
		virtual Bool canRemoveQueuedUnit(SpawnArmyNugget *nugget, Int index);
		virtual Bool canSelectBattle(LivingWorldBattle *battle);
		virtual Bool shouldEndTutorial();
		virtual Int getResolutionOptions(LivingWorldBattle *battle);

	private:
		Tutorial *m_tutorial;
		AudioEventInfoRef m_audio;
		AudioHandle m_audioHandle;
		AsciiString m_text;
		SessionTask *m_task;
		Bool m_taskCreated;
		Bool m_clearPreviousText;
	};

	class LogicTurnPhase
	{
	public:
		virtual ~LogicTurnPhase();
		PhaseSession *getCurrentSession();
		Bool hasNextSession();

	private:
		friend class LogicTurn;
		Tutorial *m_tutorial;
		Int m_phase;
		_STL::vector<PhaseSession *> m_sessions;
		Int m_sessionIndex;
	};

	class LogicTurn
	{
	public:
		virtual ~LogicTurn();
		LogicTurnPhase *getCurrentPhase();

	private:
		friend class Tutorial;
		Tutorial *m_tutorial;
		Int m_turn;
		_STL::vector<LogicTurnPhase *> m_phases;
	};

	class Tutorial : public ActionRules
	{
	public:
		LogicTurn *getCurrentTurn();
		LogicTurnPhase *getCurrentPhase();
		PhaseSession *getCurrentSession();
		virtual Bool canSelectArmy(LivingWorldArmy *army);
		virtual Bool canDisbandArmyMember(ArmySummaryEntry *entry);
		virtual Bool canExchangeArmyMembers(LivingWorldArmy *army, LivingWorldArmy *destination);
		virtual Bool canArmyEnterRegion(LivingWorldArmy *army, LivingWorldRegion *region);
		virtual Bool canCancelMove(LivingWorldArmy *army);
		virtual Bool canSelectBuildPlot(LivingWorldBuildPlot *plot);
		virtual Bool canSelectBuilding(LivingWorldBuilding *building);
		virtual Bool canCancelConstruction(LivingWorldBuildPlot *plot);
		virtual Bool canBuildUnit(SpawnArmyNugget *nugget, Int unitID);
		virtual Bool canQueueUnit(SpawnArmyNugget *nugget, Int unitID);
		virtual Bool canRemoveQueuedUnit(SpawnArmyNugget *nugget, Int index);
		virtual Bool canSelectBattle(LivingWorldBattle *battle);
		virtual Bool shouldEndTutorial();
		virtual Int getResolutionOptions(LivingWorldBattle *battle);

	private:
		_STL::vector<TutorialListener *> m_listeners;
		Int m_listenerIndex;
		_STL::vector<LogicTurn *> m_turns;
		Bool m_unk0x20;
	};

	typedef char SessionTaskSize[sizeof(SessionTask) == 0x20 ? 1 : -1];
	typedef char PhaseSessionSize[sizeof(PhaseSession) == 0x1C ? 1 : -1];
	typedef char LogicTurnPhaseSize[sizeof(LogicTurnPhase) == 0x1C ? 1 : -1];
	typedef char LogicTurnSize[sizeof(LogicTurn) == 0x18 ? 1 : -1];
	typedef char TutorialSize[sizeof(Tutorial) == 0x24 ? 1 : -1];
}

#endif
