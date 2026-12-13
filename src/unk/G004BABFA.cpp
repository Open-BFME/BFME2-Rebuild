// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004BABFA name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/ReflectDamage.h"
#include "GameLogic/Module/ReflectDamageModuleData.h"
#include "GameLogic/Damage.h"
#include "GameLogic/GameLogic.h"
#include "GameLogic/Object.h"

// FUNCTION: BFME2 0x004BABFA size=137 name=?onDamage@ReflectDamage@@UAEXPAVDamageInfo@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void ReflectDamage::onDamage(DamageInfo *damageInfo)
{
	const ReflectDamageModuleData *data = static_cast<const ReflectDamageModuleData *>(m_moduleData);
	if (damageInfo->in.m_damageType == DAMAGE_REFLECTED)
		return;
	if (!getDamageTypeFlag(data->m_damageTypesToReflect, damageInfo->in.m_damageType))
		return;
	Object *source = TheGameLogic->findObjectByID(damageInfo->in.m_sourceID);
	if (source)
	{
		DamageInfo reflected;
		Real amount = damageInfo->in.m_amount * data->m_reflectDamagePercentage;
		reflected.in.m_damageFXOverride = DAMAGEFX_REFLECTED;
		reflected.in.m_deathType = DEATH_CRUSHED;
		reflected.in.m_damageType = DAMAGE_REFLECTED;
		reflected.in.m_sourceID = getObject()->getID();
		reflected.in.m_amount = amount > data->m_minimumDamageToReflect ? amount : data->m_minimumDamageToReflect;
		source->attemptDamage(&reflected);
	}
}
