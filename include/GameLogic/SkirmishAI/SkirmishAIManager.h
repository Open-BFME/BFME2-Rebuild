#pragma once

#include <stddef.h>
#include <map>
#include <vector>
#include "Common/AsciiString.h"
#include "Common/GameType.h"
#include "Common/Vector.h"
#include "Common/Snapshot.h"
#include "Common/SubsystemInterface.h"
#include "GameLogic/SkirmishAI/SkirmishAI.h"

class AIGameTeam;
class AIStatCollector;
class GateOpenBehaviorList;
class Object;
class Player;
class Team;
class TeamPrototype;

// The army definition the skirmish brain holds (SkirmishAI::m_armyDefinition); only the per-target chances are modeled.
struct Rva002A8B59Data
{
    unsigned char m_unk0x00[0x40];
    UnsignedInt m_farmLimits[3];        // +0x40 minimum farms, money cap while farming in the first phase, money counted per farm
    unsigned char m_unk0x4C[0x4];
    float m_farmDelaySeconds;           // +0x50 how long the economy builder waits after a farm before it wants another
    unsigned char m_unk0x54[0x28];
    float m_targetChance[1];    // +0x7C, indexed by the target's +0x2C value
    unsigned char m_unk0x80[0x18];
    _STL::vector<AsciiString> m_structureCreepTemplates;    // +0x98 the structure names AIStructureCreepTactic builds, in the order it cycles them
    float m_firstPhaseSeconds;  // +0xA4 SkirmishAI::updatePhase leaves phase 0 once this many seconds have passed
    float m_secondPhaseSeconds; // +0xA8 phase 1 lasts this long after the first phase
};

// The map still spells this class Rva002A8AB1Record.
class SkirmishAI;
typedef SkirmishAI Rva002A8AB1Record;

// The per-player object list the record starts with: a leading word, then the IDs.
struct AIPlayerObjectList
{
    unsigned int m_unk0x00;
    _STL::vector<ObjectID> m_objectIDs;

    // The constructor 0x005961D6 builds two 0x44-byte ThreatInfo records here, at +0x10 and +0x54; 0x00596269 rebuilds
    // the second from the listed objects on the player's default team.
    unsigned char m_unclassifiedLists[68];
    float m_unk0x54;                    // +0x54 the second record's first value
    unsigned char m_unk0x58[64];
    _STL::vector<ObjectID> m_dozerObjectIDs;

    // Out of line in retail: the folded vector size and begin-field accessors.
    UnsignedInt size() const;
    ObjectID *const *begin() const;
};

struct Rva002A8F24Record
{
    // ScoreKeeper::updateFrame (0x0039D1F1) adds this field to the
    // player's frame money after following the +0x0C pointer.
    struct ScoreMoneySource
    {
        unsigned char m_unk0x00[0x14];
        int m_moneyForScore;

        void withdrawSavedAmount(unsigned int amount);
    };

    AIPlayerObjectList *m_objectList;
    unsigned char m_unk0x04[0x4];
    AIPlayerObjectList *m_fortressList;
    ScoreMoneySource *m_scoreMoneySource;
};

// Construction puts SubsystemInterface first and Snapshot at +0xC.
// GetSnapshotName returns the subsystem's class name.
class SkirmishAIManager : public SubsystemInterface, public Snapshot
{
public:
    SkirmishAIManager();
    virtual ~SkirmishAIManager();

    virtual void init() {}
    virtual void reset();
    virtual void update();
    virtual void xfer(Xfer *xfer);

    void UnRegister(Object *object);
    void rva002A9365(Object *object);
    void findPreSpawnedObjects();
    Rva002A8F24Record *rva002A8F24(Player *player);
    Rva002A8AB1Record *rva002A8AB1(Player *player);
    SkirmishAI *rva002A8AE4(Player *player);
    AIGameTeam *rva002A8B24(Player *player);
    Rva002A8B59Data *rva002A8B59(Player *player);
    void *rva002A8B73(void *player, int index);

    unsigned char m_unk0x010[0x840];
    float m_aiRevivalCostDiscountLimit;
    float m_aiRevivalTimeDiscountLimit;
    unsigned char m_unk0x858[0x8];
    // Player::setPlayerType also creates AI for non-computer skirmish players when set.
    bool m_forceSkirmishPlayerAI;
    unsigned char m_unk0x861[0xF];
    // AITactic::updateTeamInfos re-records a team's position once it has moved farther than this.
    float m_tacticTeamMoveDistance;
    // AITactic::isTeamIdle counts a team idle once its record has waited this many seconds of logic frames.
    float m_tacticTeamIdleSeconds;
    unsigned char m_unk0x878[0xC];
    float m_enemyDozerTargetRadius;
    unsigned char m_unk0x888[0x80];
    _STL::map<Int, AIStatCollector *> m_statCollectors;
    _STL::vector<AIGameTeam *> m_gameTeams;
    // Side name key to the unit each side's AI uses as its dozer.
    _STL::map<Int, AsciiString> m_dozerAssignments;
    unsigned char m_unk0x92C[0x8];
    // Objects of the linked-to-flag kind; UnRegister drops them again.
    _STL::vector<ObjectID> m_flagObjectIDs;
    // Created by the manager and used by GateOpenAndCloseBehavior.
    GateOpenBehaviorList *m_gateList;

protected:
    virtual void loadPostProcess() {}
    virtual const char *GetSnapshotName() const;
};

typedef SkirmishAIManager Rva002A8F24;

// GameEngine allocates this exact size before calling the constructor.
typedef char SkirmishAIManagerSizeCheck[sizeof(SkirmishAIManager) == 0x944 ? 1 : -1];
typedef char SkirmishAIManagerStatCollectorsOffset[offsetof(SkirmishAIManager, m_statCollectors) == 0x908 ? 1 : -1];
typedef char SkirmishAIManagerGameTeamsOffset[offsetof(SkirmishAIManager, m_gameTeams) == 0x914 ? 1 : -1];
typedef char SkirmishAIManagerDozerAssignmentsOffset[offsetof(SkirmishAIManager, m_dozerAssignments) == 0x920 ? 1 : -1];
typedef char SkirmishAIManagerGateListOffset[offsetof(SkirmishAIManager, m_gateList) == 0x940 ? 1 : -1];

extern SkirmishAIManager *TheSkirmishAIManager;
