#pragma once

#include <stddef.h>

class AITarget;
class Player;

// The common base of the target heuristics: a vtable and one int that the
// constructor stores from its argument. The six derived constructors pass 0, 1,
// 2 or 3; the target chooser runs only the heuristics whose value equals the
// target's matching field.
class AITargetHeuristic
{
public:
    AITargetHeuristic(int value);
    virtual ~AITargetHeuristic();
    virtual void findBestTarget(AITarget *target, Player *player, Player *targetPlayer) = 0;
    virtual void clear();

    int m_unk0x04;
};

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
