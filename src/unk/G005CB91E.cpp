// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005CB91E name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameClient/LivingWorldEntryClassifier.h"

// FUNCTION: BFME2 0x005CB91E size=179 name=?rva005CB91E@Rva005CB91E@@QAEHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
int LivingWorldEntryClassifier::classify(int id)
{
	if (m_checkArmies) {
		LivingWorldArmyEntry *army = findLivingWorldArmyEntry(id);
		if (army != NULL) {
			if (army->m_owner != NULL) {
				if (m_filter->acceptArmyOwner(army->m_owner)) {
					return ARMY_OWNER;
				}
			} else if (m_filter->acceptArmy(army)) {
				return ARMY;
			}
		}
	}

	if (m_checkUnits) {
		LivingWorldUnitEntry *unit = findLivingWorldUnitEntry(id);
		if (unit != NULL) {
			if (unit->m_owner != NULL) {
				if (m_filter->acceptUnitOwner(unit->m_owner)) {
					return UNIT_OWNER;
				}
			} else if (m_filter->acceptUnit(unit)) {
				return UNIT;
			}
		}
	}

	if (m_checkStructures) {
		LivingWorldStructureEntry *structure = findLivingWorldStructureEntry(id);
		if (structure != NULL) {
			if (structure->m_owner != NULL) {
				if (m_filter->acceptStructureOwner(structure->m_owner)) {
					return STRUCTURE_OWNER;
				}
			} else if (m_filter->acceptStructure(structure)) {
				return STRUCTURE;
			}
		}
	}

	return NONE;
}
