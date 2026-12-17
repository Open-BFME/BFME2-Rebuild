#pragma once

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
