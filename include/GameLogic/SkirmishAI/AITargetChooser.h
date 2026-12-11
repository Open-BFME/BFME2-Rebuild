#pragma once

#include "Common/Vector.h"

class AIEnemyManager;
class AITarget;
class AITargetHeuristic;
class Player;
class AITargetChooser
{
public:
    AITarget *getBestTarget();

private:
    bool isAchievableTarget(AITarget *target);
    Player *m_player;
    AIEnemyManager *m_enemyManager;
    _STL::vector<AITarget *> m_targets;
    _STL::vector<AITargetHeuristic *> m_heuristics;
};

typedef char AITargetChooserSize[sizeof(AITargetChooser) == 32 ? 1 : -1];
