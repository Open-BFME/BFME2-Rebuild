// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
// CanAttackResult: the answer ActionManager::getCanAttackObject (0x0041C6CF) gives. Values from
// InGameUI::getCanSelectedObjectsAttack 0x0029C779: it starts the "best" at NOT_POSSIBLE and the
// "worst" at 3, returns 1 for an action it does not handle, and takes the larger result for
// SELECTION_ANY and the smaller for SELECTION_ALL. Only the evidenced values are named.
enum CanAttackResult
{
	ATTACKRESULT_NOT_POSSIBLE = 0,
	ATTACKRESULT_INVALID_SHOT = 1,
	ATTACKRESULT_POSSIBLE_AFTER_MOVING = 2,	// PartitionFilterPossibleToAttack::allow 0x00260FD0 accepts 2 and 3
	ATTACKRESULT_POSSIBLE = 3
};

// How an attack check treats its target; the first four values of Zero Hour's enum.
enum AbleToAttackType
{
	ATTACK_NEW_TARGET = 0,
	ATTACK_NEW_TARGET_FORCED = 1,
	ATTACK_CONTINUED_TARGET = 2,
	ATTACK_CONTINUED_TARGET_FORCED = 3
};
