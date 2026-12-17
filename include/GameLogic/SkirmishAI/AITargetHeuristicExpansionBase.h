#pragma once

#include <stddef.h>
#include "GameLogic/SkirmishAI/AITargetHeuristic.h"

class AITarget;
class Player;

// The target chooser allocates twelve bytes. The final virtual clears the
// expansion counter.
class AITargetHeuristicExpansionBase : public AITargetHeuristic
{
public:
    AITargetHeuristicExpansionBase();
    virtual ~AITargetHeuristicExpansionBase();
    virtual void findBestTarget(AITarget *target, Player *player, Player *targetPlayer);
    virtual void clear();

    bool wantsToExpand(Player *player);

    unsigned int m_expansionChecks;
};

typedef char AITargetHeuristicExpansionBaseSize[
    sizeof(AITargetHeuristicExpansionBase) == 12 ? 1 : -1];
typedef char AITargetHeuristicExpansionBaseCounterOffset[
    offsetof(AITargetHeuristicExpansionBase, m_expansionChecks) == 8 ? 1 : -1];
