// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00484DF4 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00484DF4 size=153 name=??0PassiveAreaEffectBehaviorModuleData@@QAE@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "GameLogic/Module/PassiveAreaEffectBehaviorModuleData.h"
PassiveAreaEffectBehaviorModuleData::PassiveAreaEffectBehaviorModuleData()
	: m_effectRadius(200.0f),
	  m_healPercentPerSecond(0.0f),
	  m_pingDelay(15),
	  m_upgradeRequired(),
	  m_nonStackable(false),
	  m_antiFX(NULL),
	  m_healFX(NULL)
{
	m_modifierName.clear();
	m_antiCategories.clear();
}
