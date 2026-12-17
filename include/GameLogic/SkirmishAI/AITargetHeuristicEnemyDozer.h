#pragma once

class AITarget;
class Player;
class Thing;

class AITargetHeuristicEnemyDozer
{
public:
    int isValidTarget(Thing *targetThing, void *context);
    void findBestTarget(AITarget *target, Player *attackingPlayer, Player *targetPlayer);
};
