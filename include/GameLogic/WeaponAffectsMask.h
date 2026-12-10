// WeaponAffectsMask.h: the RadiusDamageAffects bits of a WeaponTemplate.
// Target facts: the bit order is retail's INI name table (SELF, ALLIES, ENEMIES,
// NEUTRALS, SUICIDE, NOT_SIMILAR, NOT_AIRBORNE, PROJECTILES, SAME_HEIGHT_ONLY, MINES).
// Names: Zero Hour's WeaponAffectsMaskType, extended with the table's later entries.
//
// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#ifndef BFME2_WEAPONAFFECTSMASK_H
#define BFME2_WEAPONAFFECTSMASK_H

enum WeaponAffectsMaskType
{
	WEAPON_AFFECTS_SELF = 0x01,
	WEAPON_AFFECTS_ALLIES = 0x02,
	WEAPON_AFFECTS_ENEMIES = 0x04,
	WEAPON_AFFECTS_NEUTRALS = 0x08,
	WEAPON_KILLS_SELF = 0x10,
	WEAPON_DOESNT_AFFECT_SIMILAR = 0x20,
	WEAPON_DOESNT_AFFECT_AIRBORNE = 0x40,
	WEAPON_AFFECTS_PROJECTILES = 0x80,
	WEAPON_AFFECTS_SAME_HEIGHT_ONLY = 0x100,
	WEAPON_AFFECTS_MINES = 0x200
};

#endif
