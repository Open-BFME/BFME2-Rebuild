// ProjectileNuggetFireInfo.h: the firing context a weapon nugget is given.
// Partial layout.
// Target facts: the base nugget's canAffectObject reads the weapon template's
// RadiusDamageAffects mask through the second word and looks the source object up
// by the ID in the third.
// Name: the ledger's spelling of the first argument of the nugget virtuals.
#pragma once
#ifndef BFME2_PROJECTILENUGGETFIREINFO_H
#define BFME2_PROJECTILENUGGETFIREINFO_H

#include <stddef.h>
#include "Common/GameType.h"
#include "GameLogic/WeaponTemplate.h"

struct ProjectileNuggetFireInfo
{
	UnsignedInt getAffectsMask() const;

	UnsignedByte m_unk0x00[4];
	const WeaponTemplate *m_weaponTemplate;				// 0x04
	ObjectID m_sourceID;									// 0x08
};
typedef char ProjectileNuggetFireInfo_off_m_weaponTemplate[(offsetof(ProjectileNuggetFireInfo, m_weaponTemplate) == 0x04) ? 1 : -1];
typedef char ProjectileNuggetFireInfo_off_m_sourceID[(offsetof(ProjectileNuggetFireInfo, m_sourceID) == 0x08) ? 1 : -1];

#endif
