// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004AFC5F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include <set>
#include <string.h>
#include "Common/INI.h"
#include "Common/INIException.h"
#include "Common/INI/FieldParse.h"
#include "GameLogic/Module/RespawnUpdateModuleData.h"
#include "GameLogic/Module/RespawnUpdate.h"
// FUNCTION: BFME2 0x004AFC5F size=524 name=?iniParseDefaultRule@RespawnUpdate@@SAXPAVINI@@PAX1PBX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void RespawnUpdate::iniParseDefaultRule(INI *ini, void *instance, void *store, const void *userData)
{
	std::set<RespawnRule> *rules = static_cast<std::set<RespawnRule> *>(store);
	RespawnRule rule;
	rule.m_level = 1;
	rule.m_cost = 0;
	rule.m_time = 0;
	rule.m_healthFraction = 1.0f;
	rule.m_autoSpawn = false;
	if (rules->find(rule) != rules->end())
		throw INIException(3, "RespawnUpdate::iniParseDefaultRule -- Duplicate RespawnRules entry.");

	const char *token;

	token = ini->getNextToken(ini->getSepsColon());
	if (token == 0 || _strcmpi(token, "AutoSpawn") != 0)
		throw INIException(3,
			"RespawnUpdate::iniParseDefaultRule -- RespawnRules entry expecting 'AutoSpawn:Yes' or 'AutoSpawn:No' entry. You specified %s.",
			token);
	if (strcmp(token, "AutoSpawn") != 0)
		throw INIException(3,
			"RespawnUpdate::iniParseDefaultRule -- RespawnRules entry for 'AutoSpawn:Yes' or 'AutoSpawn:No' is case sensitive. You specified %s.",
			token);
	INI::parseBool(ini, instance, &rule.m_autoSpawn, 0);

	token = ini->getNextToken(ini->getSepsColon());
	if (token == 0 || _strcmpi(token, "Cost") != 0)
		throw INIException(3,
			"RespawnUpdate::iniParseDefaultRule -- RespawnRules entry expecting 'Cost' entry. You specified %s.",
			token);
	if (strcmp(token, "Cost") != 0)
		throw INIException(3,
			"RespawnUpdate::iniParseDefaultRule -- RespawnRules entry for 'Cost' is case sensitive. You specified %s.",
			token);
	INI::parseUnsignedInt(ini, instance, &rule.m_cost, 0);

	token = ini->getNextToken(ini->getSepsColon());
	if (token == 0 || _strcmpi(token, "Time") != 0)
		throw INIException(3,
			"RespawnUpdate::iniParseDefaultRule -- RespawnRules entry expecting 'Time' entry. You specified %s.",
			token);
	if (strcmp(token, "Time") != 0)
		throw INIException(3,
			"RespawnUpdate::iniParseDefaultRule -- RespawnRules entry for 'Time' is case sensitive. You specified %s.",
			token);
	INI::parseInt(ini, instance, &rule.m_time, 0);

	token = ini->getNextToken(ini->getSepsColon());
	if (token == 0 || _strcmpi(token, "Health") != 0)
		throw INIException(3,
			"RespawnUpdate::iniParseDefaultRule -- RespawnRules entry expecting 'Health' entry. You specified %s.",
			token);
	if (strcmp(token, "Health") != 0)
		throw INIException(3,
			"RespawnUpdate::iniParseDefaultRule -- RespawnRules entry for 'Health' is case sensitive. You specified %s.",
			token);
	INI::parsePercentToReal(ini, instance, &rule.m_healthFraction, 0);

	rules->insert(rule);
}

// FUNCTION: BFME2 0x004AFE6C size=742 name=?iniParseNewRuleForLevel@RespawnUpdate@@SAXPAVINI@@PAX1PBX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void RespawnUpdate::iniParseNewRuleForLevel(INI *ini, void *instance, void *store, const void *userData)
{
	std::set<RespawnRule> *rules = static_cast<std::set<RespawnRule> *>(store);
	RespawnRule defaultRule;
	defaultRule.m_level = 1;
	defaultRule.m_cost = 0;
	defaultRule.m_time = 0;
	defaultRule.m_healthFraction = 1.0f;
	defaultRule.m_autoSpawn = false;
	std::set<RespawnRule>::iterator found = rules->find(defaultRule);
	if (found == rules->end())
		throw INIException(3, "RespawnUpdate::iniParseNewRuleForLevel -- You cannot parse a 'RespawnEntry' before 'RespawnRules'. Please add a 'RespawnRules' -- which represents level 1.");
	defaultRule = *found;

	RespawnRule rule;
	rule.m_level = 0;
	rule.m_cost = 0;
	rule.m_time = 0;
	rule.m_healthFraction = 1.0f;
	rule.m_autoSpawn = false;
	const char *token = ini->getNextToken(ini->getSepsColon());
	if (token == 0 || _strcmpi(token, "Level") != 0)
		throw INIException(3, "RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry expecting 'Level' entry. You specified %s.", token);
	if (strcmp(token, "Level") != 0)
		throw INIException(3, "RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry for 'Level' is case sensitive. You specified %s.", token);
	INI::parseUnsignedInt(ini, instance, &rule.m_level, 0);
	if (rules->find(rule) != rules->end())
		throw INIException(3, "RespawnUpdate::iniParseNewRuleForLevel -- Multiple 'RespawnEntry' with the same level of %d. You may only have one!", rule.m_level);

	rule.m_autoSpawn = defaultRule.m_autoSpawn;
	rule.m_cost = defaultRule.m_cost;
	rule.m_time = defaultRule.m_time;
	rule.m_healthFraction = defaultRule.m_healthFraction;

	token = ini->getNextTokenOrNull(ini->getSepsColon());
	Bool seenAutoSpawn = false;
	Bool seenCost = false;
	Bool seenTime = false;
	Bool seenHealth = false;
	while (token != 0)
	{
		if (_strcmpi(token, "AutoSpawn") == 0)
		{
			if (seenAutoSpawn)
				throw INIException(3, "RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d entry for 'AutoSpawn:Yes' or 'AutoSpawn:No' exists multiple times. Please remove one!", rule.m_level);
			if (strcmp(token, "AutoSpawn") != 0)
				throw INIException(3, "RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d entry for 'AutoSpawn:Yes' or 'AutoSpawn:No' is case sensitive. You specified %s.", rule.m_level, token);
			INI::parseBool(ini, instance, &rule.m_autoSpawn, 0);
			seenAutoSpawn = true;
		}
		else if (strcmp(token, "Cost") == 0)
		{
			if (seenCost)
				throw INIException(3, "RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d entry for 'Cost' exists multiple times. Please remove one!", rule.m_level);
			if (strcmp(token, "Cost") != 0)
				throw INIException(3, "RespawnUpdate::iniParseNewRuleForLevel -- RespawnRules Level:%d entry for 'Cost' is case sensitive. You specified %s.", rule.m_level, token);
			INI::parseUnsignedInt(ini, instance, &rule.m_cost, 0);
			seenCost = true;
		}
		else if (strcmp(token, "Time") == 0)
		{
			if (seenTime)
				throw INIException(3, "RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d Level:%d entry for 'Cost' exists multiple times. Please remove one!", rule.m_level);
			if (strcmp(token, "Time") != 0)
				throw INIException(3, "RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d entry for 'Time' is case sensitive. You specified %s.", rule.m_level, token);
			INI::parseInt(ini, instance, &rule.m_time, 0);
			seenTime = true;
		}
		else if (strcmp(token, "Health") == 0)
		{
			if (seenHealth)
				throw INIException(3, "RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d entry for 'Cost' exists multiple times. Please remove one!", rule.m_level);
			if (strcmp(token, "Health") != 0)
				throw INIException(3, "RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d entry for 'Health' is case sensitive. You specified %s.", rule.m_level, token);
			INI::parsePercentToReal(ini, instance, &rule.m_healthFraction, 0);
			seenHealth = true;
		}
		token = ini->getNextTokenOrNull(ini->getSepsColon());
	}

	rules->insert(rule);
}

static const FieldParse s_respawnUpdateModuleDataFieldParse[] =
{
	{ "DeathAnim", BitFlags<591>::parseFromINI, 0, 0xC },
	{ "DeathFX", INI::parseFXList, 0, 0xF0 },
	{ "DeathAnimationTime", INI::parseDurationUnsignedInt, 0, 0xFC },
	{ "InitialSpawnAnim", BitFlags<591>::parseFromINI, 0, 0xA4 },
	{ "InitialSpawnFX", INI::parseFXList, 0, 0xF8 },
	{ "InitialSpawnAnimationTime", INI::parseDurationUnsignedInt, 0, 0x104 },
	{ "RespawnAnim", BitFlags<591>::parseFromINI, 0, 0x58 },
	{ "RespawnFX", INI::parseFXList, 0, 0xF4 },
	{ "RespawnAnimationTime", INI::parseDurationUnsignedInt, 0, 0x100 },
	{ "AutoRespawnAtObjectFilter", iniParseObjectFilter, 0, 0x8 },
	{ "RespawnRules", RespawnUpdate::iniParseDefaultRule, 0, 0x10C },
	{ "RespawnEntry", RespawnUpdate::iniParseNewRuleForLevel, 0, 0x10C },
	{ "ButtonImage", INI::parseAsciiString, 0, 0x118 },
	{ "RespawnAsTemplate", INI::parseAsciiString, 0, 0x11C },
	{ 0, 0, 0, 0 }
};

// FUNCTION: BFME2 0x004B0153 size=17 name=?buildFieldParse@RespawnUpdateModuleData@@SAXAAVMultiIniFieldParse@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void RespawnUpdateModuleData::buildFieldParse(MultiIniFieldParse &parse)
{
	parse.add(s_respawnUpdateModuleDataFieldParse, 0);
}

