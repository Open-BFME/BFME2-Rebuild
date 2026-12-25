#pragma once

#include "Common/GameType.h"
#include "Common/Vector.h"

class AIEnemyManager;
class AITarget;
class AITargetHeuristic;
class Player;

// The army definition as the ledger spells getArmyDef's result: the record SkirmishAI::m_armyDefinition points to
// (Rva002A8B59Data in SkirmishAIManager.h). The field names are the INI keys in the parse table at 0x0083B5E8.
struct Rva00505289Data
{
    unsigned char m_unk0x00[0x6C];
    Real m_secondsTillTargetsCanExpire;     // +0x6C
    Real m_chanceForTargetToExpire;         // +0x70 parsed as a percentage; a roll at or above it expires the target
};

class AITargetChooser
{
public:
    Player *rva0050539C();
    AITarget *getBestTarget();
    AITarget *rva00505408(int serial);

private:
    Rva00505289Data *getArmyDef();
    bool rva005052AE(AITarget *target);
    bool isAchievableTarget(AITarget *target);
    Player *m_player;
    AIEnemyManager *m_enemyManager;
    _STL::vector<AITarget *> m_targets;
    _STL::vector<AITargetHeuristic *> m_heuristics;
};

typedef char AITargetChooserSize[sizeof(AITargetChooser) == 32 ? 1 : -1];
