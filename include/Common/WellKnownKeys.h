// WellKnownKeys.h: the StaticNameKey globals for the well-known Dict keys (Zero Hour's
// Common/WellKnownKeys.h). Only the team and object keys this tree reads are declared; the definitions
// are retail data symbols, not source.
#pragma once
#ifndef BFME2_WELLKNOWNKEYS_H
#define BFME2_WELLKNOWNKEYS_H

#include "Common/StaticNameKey.h"

extern const StaticNameKey TheKey_teamName;
extern const StaticNameKey TheKey_teamOwner;
extern const StaticNameKey TheKey_teamIsSingleton;
extern const StaticNameKey TheKey_teamHome;
extern const StaticNameKey TheKey_teamUnitType1;
extern const StaticNameKey TheKey_teamUnitMinCount1;
extern const StaticNameKey TheKey_teamUnitMaxCount1;
extern const StaticNameKey TheKey_teamUnitExperienceLevel1;
extern const StaticNameKey TheKey_teamUnitUpgradeList1;
extern const StaticNameKey TheKey_teamUnitType2;
extern const StaticNameKey TheKey_teamUnitMinCount2;
extern const StaticNameKey TheKey_teamUnitMaxCount2;
extern const StaticNameKey TheKey_teamUnitExperienceLevel2;
extern const StaticNameKey TheKey_teamUnitUpgradeList2;
extern const StaticNameKey TheKey_teamUnitType3;
extern const StaticNameKey TheKey_teamUnitMinCount3;
extern const StaticNameKey TheKey_teamUnitMaxCount3;
extern const StaticNameKey TheKey_teamUnitExperienceLevel3;
extern const StaticNameKey TheKey_teamUnitUpgradeList3;
extern const StaticNameKey TheKey_teamUnitType4;
extern const StaticNameKey TheKey_teamUnitMinCount4;
extern const StaticNameKey TheKey_teamUnitMaxCount4;
extern const StaticNameKey TheKey_teamUnitExperienceLevel4;
extern const StaticNameKey TheKey_teamUnitUpgradeList4;
extern const StaticNameKey TheKey_teamUnitType5;
extern const StaticNameKey TheKey_teamUnitMinCount5;
extern const StaticNameKey TheKey_teamUnitMaxCount5;
extern const StaticNameKey TheKey_teamUnitExperienceLevel5;
extern const StaticNameKey TheKey_teamUnitUpgradeList5;
extern const StaticNameKey TheKey_teamUnitType6;
extern const StaticNameKey TheKey_teamUnitMinCount6;
extern const StaticNameKey TheKey_teamUnitMaxCount6;
extern const StaticNameKey TheKey_teamUnitExperienceLevel6;
extern const StaticNameKey TheKey_teamUnitUpgradeList6;
extern const StaticNameKey TheKey_teamUnitType7;
extern const StaticNameKey TheKey_teamUnitMinCount7;
extern const StaticNameKey TheKey_teamUnitMaxCount7;
extern const StaticNameKey TheKey_teamUnitExperienceLevel7;
extern const StaticNameKey TheKey_teamUnitUpgradeList7;
extern const StaticNameKey TheKey_teamOnCreateScript;
extern const StaticNameKey TheKey_teamEventsList;
extern const StaticNameKey TheKey_teamOnIdleScript;
extern const StaticNameKey TheKey_teamInitialIdleSeconds;
extern const StaticNameKey TheKey_teamEnemySightedScript;
extern const StaticNameKey TheKey_teamAllClearScript;
extern const StaticNameKey TheKey_teamOnDestroyedScript;
extern const StaticNameKey TheKey_teamDestroyedThreshold;
extern const StaticNameKey TheKey_teamOnUnitDestroyedScript;
extern const StaticNameKey TheKey_teamProductionPriority;
extern const StaticNameKey TheKey_teamProductionPrioritySuccessIncrease;
extern const StaticNameKey TheKey_teamProductionPriorityFailureDecrease;
extern const StaticNameKey TheKey_teamProductionCondition;
extern const StaticNameKey TheKey_teamExecutesActionsOnCreate;
extern const StaticNameKey TheKey_teamGenericScriptHook;
extern const StaticNameKey TheKey_teamTransport;
extern const StaticNameKey TheKey_teamTransportsExit;
extern const StaticNameKey TheKey_teamStartsFull;
extern const StaticNameKey TheKey_teamReinforcementOrigin;
extern const StaticNameKey TheKey_teamVeterancy;
extern const StaticNameKey TheKey_teamType;
extern const StaticNameKey TheKey_teamIsAIRecruitable;
extern const StaticNameKey TheKey_teamIsBaseDefense;
extern const StaticNameKey TheKey_teamIsPerimeterDefense;
extern const StaticNameKey TheKey_teamAutoReinforce;
extern const StaticNameKey TheKey_teamAggressiveness;
extern const StaticNameKey TheKey_teamTransportsReturn;
extern const StaticNameKey TheKey_teamAvoidThreats;
extern const StaticNameKey TheKey_teamAttackCommonTarget;
extern const StaticNameKey TheKey_teamMaxInstances;

// The map object keys Object::updateObjValuesFromMapProperties reads.
extern const StaticNameKey TheKey_objectName;
extern const StaticNameKey TheKey_objectMaxHPs;
extern const StaticNameKey TheKey_objectInitialHealth;
extern const StaticNameKey TheKey_objectExperienceLevel;
extern const StaticNameKey TheKey_objectAggressiveness;
extern const StaticNameKey TheKey_objectInitialStance;
extern const StaticNameKey TheKey_objectRecruitableAI;
extern const StaticNameKey TheKey_objectSelectable;
extern const StaticNameKey TheKey_objectStoppingDistance;
extern const StaticNameKey TheKey_objectEnabled;
extern const StaticNameKey TheKey_objectPowered;
extern const StaticNameKey TheKey_objectIndestructible;
extern const StaticNameKey TheKey_objectUnsellable;
extern const StaticNameKey TheKey_objectTargetable;
extern const StaticNameKey TheKey_objectVisualRange;
extern const StaticNameKey TheKey_objectShroudClearingDistance;
extern const StaticNameKey TheKey_objectGrantUpgrade;
extern const StaticNameKey TheKey_objectPrototypeScale;
extern const StaticNameKey TheKey_objectTime;
extern const StaticNameKey TheKey_objectWeather;
extern const StaticNameKey TheKey_objectEventsList;

#endif // BFME2_WELLKNOWNKEYS_H
