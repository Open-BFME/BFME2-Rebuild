#pragma once

#include <vector>

#include "Common/AsciiString.h"
#include "Common/ModelConditionFlags.h"
#include "Common/NameKeyGenerator.h"
#include "Common/SubsystemInterface.h"

class FXList;
class INI;
class Object;
class UpgradeTemplate;
struct FieldParse;

struct AttributeModifierEntry
{
	AttributeModifierEntry();
	~AttributeModifierEntry();

	UnsignedByte m_unk0x00[0x10];
	AsciiString m_name;
	// The store finds a modifier by its INI name key.
	NameKeyType m_nameKey;
	// The special-power preview adds positive durations to the current frame.
	Int m_duration;
	// Conditions the modifier sets on its object while active, and the ones it sets when it ends.
	ModelConditionFlags m_conditions;
	ModelConditionFlags m_endConditions;
	UnsignedByte m_unk0xB4[0x18];
	// The upgrade granted once the modifier's delay has elapsed.
	const UpgradeTemplate *m_delayedUpgrade;
	UnsignedByte m_unk0xD0[0x1];
	// Set on the old definition when an INI override replaces it.
	Bool m_isReplaced;
	UnsignedByte m_unk0xD2[0x2];

	void setName(AsciiString name);
	static const FieldParse *getFieldParse();

	const FXList *rva0040327B(Object *object);
	const FXList *rva004032D3(Object *object);
};

class AttributeModifierStore : public SubsystemInterface
{
public:
	AttributeModifierStore();
	virtual ~AttributeModifierStore();

	virtual void init();
	virtual Bool attemptReload(Bool *needsRestart);
	virtual Bool attemptRefresh();
	virtual void reset() {}
	virtual void update() {}

	AttributeModifierEntry *getCategoryContainer(Int index);
	Int rva00214713(NameKeyType nameKey);
	Int getDuration(Int index);
	const FXList *getFX(Int index, Object *object);
	const FXList *getEndFX(Int index, Object *object);
	ModelConditionFlags getConditions(Int index);
	ModelConditionFlags getEndConditions(Int index);
	const UpgradeTemplate *getDelayedUpgrade(Int index);
	void addModifier(AttributeModifierEntry *entry);
	AttributeModifierEntry *replaceModifier(Int index);

	static void parseModifierListDefinition(INI *ini);

private:
	_STL::vector<AttributeModifierEntry *> m_modifiers;
	// Definitions replaced by INI overrides are kept alive here.
	_STL::vector<AttributeModifierEntry *> m_replacedModifiers;
};

// GameEngine's allocation includes both vectors and the subsystem base.
typedef char AttributeModifierEntrySizeCheck[sizeof(AttributeModifierEntry) == 0xD4 ? 1 : -1];
typedef char AttributeModifierStoreSizeCheck[sizeof(AttributeModifierStore) == 0x24 ? 1 : -1];

extern AttributeModifierStore *TheAttributeModifierStore;
