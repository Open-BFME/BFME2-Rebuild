// AbleToAttackType.h: how an attack check treats its target; the first four values of Zero Hour's enum.
// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#ifndef BFME2_ABLETOATTACKTYPE_H
#define BFME2_ABLETOATTACKTYPE_H

enum AbleToAttackType
{
	ATTACK_NEW_TARGET = 0,
	ATTACK_NEW_TARGET_FORCED = 1,
	ATTACK_CONTINUED_TARGET = 2,
	ATTACK_CONTINUED_TARGET_FORCED = 3
};

#endif
