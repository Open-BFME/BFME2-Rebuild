// AIUpgradeHeuristic.h: the rating strategies a skirmish AI upgrade selects by type.
// The shared base has a pure rating slot followed by an inline virtual destructor.
#pragma once
#ifndef BFME2_AIUPGRADEHEURISTIC_H
#define BFME2_AIUPGRADEHEURISTIC_H

#include <stddef.h>
#include "Common/GameType.h"

class Player;
class Rva005970ED;

class Rva005DAA36
{
public:
	virtual Int getUpgradeHeuristicResult(Player *player) = 0;
	virtual ~Rva005DAA36() {}

protected:
	Rva005970ED *m_owner;
};
typedef char AIUpgradeHeuristicSize[(sizeof(Rva005DAA36) == 0x8) ? 1 : -1];

// The heuristic for type zero.
class Rva005DAA48 : public Rva005DAA36
{
public:
	Rva005DAA48(void *owner);
	virtual Int getUpgradeHeuristicResult(Player *player);
};
typedef char AIUpgradeHeuristicTypeZeroSize[(sizeof(Rva005DAA48) == 0x8) ? 1 : -1];

// The heuristic for any type without its own case.
class Rva005DAA5A : public Rva005DAA36
{
public:
	Rva005DAA5A(void *owner);
	virtual Int getUpgradeHeuristicResult(Player *player);
};
typedef char AIUpgradeHeuristicFallbackSize[(sizeof(Rva005DAA5A) == 0x8) ? 1 : -1];

// The heuristic for type one.
class Rva005DA64B : public Rva005DAA36
{
public:
	Rva005DA64B(void *owner);
	virtual Int getUpgradeHeuristicResult(Player *player);
};
typedef char AIUpgradeHeuristicTypeOneSize[(sizeof(Rva005DA64B) == 0x8) ? 1 : -1];

// The heuristic for type two.
class AIUpgradeHeuristicFactoryUnlock : public Rva005DAA36
{
public:
	AIUpgradeHeuristicFactoryUnlock(void *owner);
	virtual Int getUpgradeHeuristicResult(Player *player);

protected:
	unsigned char m_unk0x08[0xC];
};
typedef char AIUpgradeHeuristicFactoryUnlockSize[(sizeof(AIUpgradeHeuristicFactoryUnlock) == 0x14) ? 1 : -1];

// The heuristic for type three.
class Rva005DA831 : public Rva005DAA36
{
public:
	Rva005DA831(void *owner);
	virtual Int getUpgradeHeuristicResult(Player *player);

protected:
	Int m_unk0x08;
	Int m_unk0x0C;
};
typedef char AIUpgradeHeuristicTypeThreeSize[(sizeof(Rva005DA831) == 0x10) ? 1 : -1];

#endif
