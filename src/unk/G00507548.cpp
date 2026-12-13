// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00507548 name-evidence=invented
// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <math.h>
#include "GameLogic/WeaponEffects/WeaponEffectNugget.h"
#include "GameLogic/WeaponEffects/ProjectileNuggetFireInfo.h"
#include "Common/KindOf.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"
#include "Common/ThingTemplate.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"
#include "Common/Player.h"
#include "GameLogic/ObjectScriptStatusBit.h"
#include "GameLogic/WeaponAffectsMask.h"

// FUNCTION: BFME2 0x00507548 size=10 name=?get@Rva00507548PtrChase32Field@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
UnsignedInt ProjectileNuggetFireInfo::getAffectsMask() const
{
	return m_weaponTemplate->m_affectsMask;
}

// FUNCTION: BFME2 0x00507552 size=6 name=?Rva00507552Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
const FieldParse *WeaponEffectNugget::getFieldParse()
{
	static const FieldParse fieldParseTable[] =
	{
		{ "RequiredUpgradeNames", INI::parseAsciiStringVector, NULL, offsetof(WeaponEffectNugget, m_requiredUpgradeNames) },
		{ "ForbiddenUpgradeNames", INI::parseAsciiStringVector, NULL, offsetof(WeaponEffectNugget, m_forbiddenUpgradeNames) },
		{ "SpecialObjectFilter", iniParseObjectFilter, NULL, offsetof(WeaponEffectNugget, m_specialObjectFilter) },
		{ NULL, NULL, NULL, 0 }
	};
	return fieldParseTable;
}
// FUNCTION: BFME2 0x00507558 size=126 name=?rva00507558@Rva00507823@@QAEEPBX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Bool WeaponEffectNugget::isSourceUpgradeEligible(const ProjectileNuggetFireInfo *info) const
{
	if (!info)
		return false;
	Object *source = TheGameLogic->findObjectByID(info->m_sourceID);
	if (!source)
		return m_requiredUpgradeMask.any() ? false : true;
	UpgradeMaskType owned(source->m_upgrades);
	owned.orMask(source->getControllingPlayer()->m_upgradesCompleted);
	if (owned.satisfies(&m_requiredUpgradeMask, &m_forbiddenUpgradeMask))
		return true;
	return false;
}

// FUNCTION: BFME2 0x005075D6 size=372 name=?canAffectObject@WeaponEffectNugget@@UAE_NPBUProjectileNuggetFireInfo@@PAVObject@@@Z evidence=X:map request (link (from standalone link 0cf3e833)) tier=B hypothesis:mm1-gap-unit
Bool WeaponEffectNugget::canAffectObject(const ProjectileNuggetFireInfo *info, Object *victim)
{
	if (!victim)
		return false;
	if (!isSourceUpgradeEligible(info))
		return false;
	Object *source = TheGameLogic->findObjectByID(info->m_sourceID);
	if (!source)
		return isSourceUpgradeEligible(info);

	UnsignedInt affects = info->m_weaponTemplate->m_affectsMask;
	if (!(affects & WEAPON_AFFECTS_SELF))
	{
		if (source == victim)
			return false;
		if (source->getProducerID() == victim->getID() && !victim->isKindOf(KINDOF_FS_FACTORY))
			return false;
	}
	if ((affects & WEAPON_DOESNT_AFFECT_SIMILAR)
			&& source->getTemplate()->isEquivalentTo(victim->getTemplate())
			&& source->getRelationship(victim) == ALLIES)
		return false;
	if (victim->isKindOf(KINDOF_PROJECTILE) && !(affects & WEAPON_AFFECTS_PROJECTILES))
		return false;
	if ((affects & WEAPON_DOESNT_AFFECT_AIRBORNE) && victim->isSignificantlyAboveTerrain())
		return false;
	if ((affects & WEAPON_AFFECTS_SAME_HEIGHT_ONLY)
			&& fabs(victim->getPosition()->z - source->getPosition()->z) > 10.0f)
		return false;
	if (!(victim->isKindOf(KINDOF_MINE) && victim->isKindOf(KINDOF_IMMOBILE))
			&& !(victim->m_scriptStatus & OBJECT_STATUS_SCRIPT_TARGETABLE))
	{
		Relationship relationship = source->getRelationship(victim);
		if (!(relationship == NEUTRAL && victim->isKindOf(KINDOF_LINKED_TO_FLAG)))
		{
			UnsignedInt requiredMask;
			if (relationship == ALLIES)
				requiredMask = WEAPON_AFFECTS_ALLIES;
			else if (relationship == ENEMIES)
				requiredMask = WEAPON_AFFECTS_ENEMIES;
			else
				requiredMask = WEAPON_AFFECTS_NEUTRALS;
			if (!(affects & requiredMask))
				return false;
		}
	}
	if (m_specialObjectFilter.isValid()
			&& !m_specialObjectFilter.accepts(victim, source->getControllingPlayer()))
		return false;
	return true;
}

// FUNCTION: BFME2 0x0050774A size=17 name=?rva0050774A@Rva00507823@@QAEEPBXH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
Bool WeaponEffectNugget::slot02(const ProjectileNuggetFireInfo *info, Int arg)
{
	if (isSourceUpgradeEligible(info))
		return true;
	return false;
}

