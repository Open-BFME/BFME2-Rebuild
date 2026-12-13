#include "Common/LivingWorldAutoResolveBodyTemplate.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00418573 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00418573 size=55 name=?getHitpointsForLevel@LivingWorldAutoResolveBodyTemplate@@QAEMH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x004185AA size=58 name=?getRegenRateForLevel@LivingWorldAutoResolveBodyTemplate@@QAEMH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit

Real LivingWorldAutoResolveBodyTemplate::getHitpointsForLevel(Int level)
{
	_STL::map<Int, Real>::iterator it = m_hitpointsByLevel.upper_bound(level);
	if (it == m_hitpointsByLevel.end() || it->first > level) {
		if (it == m_hitpointsByLevel.begin()) {
			return 1.0f;
		}
		--it;
	}
	return it->second;
}

Real LivingWorldAutoResolveBodyTemplate::getRegenRateForLevel(Int level)
{
	_STL::map<Int, Real>::iterator it = m_regenRateByLevel.upper_bound(level);
	if (it == m_regenRateByLevel.end() || it->first > level) {
		if (it == m_regenRateByLevel.begin()) {
			return 0.0f;
		}
		--it;
	}
	return it->second;
}
