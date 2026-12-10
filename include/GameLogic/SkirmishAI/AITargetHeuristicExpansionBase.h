#pragma once

#include <stddef.h>

class AITarget;
class Player;

// The target chooser allocates twelve bytes. The final virtual clears the
// expansion counter; the leading base payload is not yet named.
class AITargetHeuristicExpansionBase
{
public:
    virtual ~AITargetHeuristicExpansionBase();
    virtual void findBestTarget(AITarget *target, Player *player, int context);
    virtual void clear();

    bool wantsToExpand(Player *player);

    unsigned char m_baseData[4];
    unsigned int m_expansionChecks;
};

typedef char AITargetHeuristicExpansionBaseSize[
    sizeof(AITargetHeuristicExpansionBase) == 12 ? 1 : -1];
typedef char AITargetHeuristicExpansionBaseCounterOffset[
    offsetof(AITargetHeuristicExpansionBase, m_expansionChecks) == 8 ? 1 : -1];
