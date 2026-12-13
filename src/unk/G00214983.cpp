// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00214983 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00214983 size=34 name=?GetCategoryContainer@AttributeModifierStore@@QAEPAXH@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "GameLogic/AttributeModifierStore.h"

AttributeModifierEntry *AttributeModifierStore::getCategoryContainer(Int index)
{
	if (index >= 0 && (UnsignedInt)index < m_modifiers.size())
		return m_modifiers[index];
	return 0;
}
// FUNCTION: BFME2 0x00214A8A size=61 name=?rva00214A8A@AttributeModifierStore@@QAEXXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
