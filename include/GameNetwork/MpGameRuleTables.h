// MpGameRuleTables.h: the constant tables behind the multiplayer game rules.
// There are two rule sets, each with a table of rules that take one of several values and a table of rules that are on or off. The rule
// numbers index the ten values MpGameRules::GetDefaults fills. The tables lie at VA 0x00DD236C to 0x00DD2397.
#pragma once
#ifndef BFME2_MPGAMERULETABLES_H
#define BFME2_MPGAMERULETABLES_H

#include "Common/GameType.h"

// One value a rule can take and its label in the string file.
struct RuleValue
{
	const char *m_label;
	Int m_value;
};

// A rule with a list of values, shown as a combo box.
struct RuleCombo
{
	Int m_rule;
	const RuleValue *m_values;
	Int m_valueCount;
	Int m_defaultIndex;			// index into m_values
};

// A rule that is on or off, shown as a check box.
struct RuleCheck
{
	Int m_rule;
	Bool m_defaultValue;
};

const RuleCombo *const *Rva00559F48Get(Int mode);	// 0x00559F48: the rules with values of a rule set
const RuleCheck *const *Rva00559F63Get(Int mode);	// 0x00559F63: the on/off rules of a rule set
Int Rva00559F7EGet(Int mode);						// 0x00559F7E: the number of rules with values
Int Rva00559F95Get(Int mode);						// 0x00559F95: the number of on/off rules

#endif
