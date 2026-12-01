// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004AFC5F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"
#include "GameLogic/Module/RespawnUpdateModuleData.h"
#include "GameLogic/Module/RespawnUpdate.h"
#include <set>
#include <string.h>
#include "Common/INIException.h"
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

	const char *token = ini->getNextToken(ini->getSepsColon());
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
	INI::parseInt(ini, instance, &rule.m_cost, 0);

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
	INI::parseReal(ini, instance, &rule.m_healthFraction, 0);

	rules->insert(rule);
}

// FUNCTION: BFME2 0x004AFE6C size=742 name=?iniParseNewRuleForLevel@RespawnUpdate@@SAXPAVINI@@PAX1PBX@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
void RespawnUpdate::iniParseNewRuleForLevel(INI *ini, void *instance, void *store, const void *userData)
{
	std::set<RespawnRule> *rules = static_cast<std::set<RespawnRule> *>(store);
	RespawnRule rule;
	rule.m_level = 1;
	rule.m_cost = 0;
	rule.m_time = 0;
	rule.m_healthFraction = 1.0f;
	rule.m_autoSpawn = false;
	std::set<RespawnRule>::iterator defaultRule = rules->find(rule);
	if (defaultRule == rules->end())
		throw INIException(3,
			"RespawnUpdate::iniParseNewRuleForLevel -- You cannot parse a 'RespawnEntry' before 'RespawnRules'. Please add a 'RespawnRules' -- which represents level 1.");
	rule = *defaultRule;

	RespawnRule entry;
	entry.m_level = 0;
	entry.m_cost = 0;
	entry.m_time = 0;
	entry.m_healthFraction = 1.0f;
	entry.m_autoSpawn = false;

	const char *token = ini->getNextToken(ini->getSepsColon());
	if (token == 0 || _strcmpi(token, "Level") != 0)
		throw INIException(3,
			"RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry expecting 'Level' entry. You specified %s.",
			token);
	if (strcmp(token, "Level") != 0)
		throw INIException(3,
			"RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry for 'Level' is case sensitive. You specified %s.",
			token);
	INI::parseInt(ini, instance, &entry.m_level, 0);
	if (rules->find(entry) != rules->end())
		throw INIException(3,
			"RespawnUpdate::iniParseNewRuleForLevel -- Multiple 'RespawnEntry' with the same level of %d. You may only have one!",
			entry.m_level);

	entry.m_autoSpawn = rule.m_autoSpawn;
	entry.m_cost = rule.m_cost;
	entry.m_time = rule.m_time;
	entry.m_healthFraction = rule.m_healthFraction;

	token = ini->getNextTokenOrNull(ini->getSepsColon());
	Bool hasAutoSpawn = false;
	Bool hasCost = false;
	Bool hasTime = false;
	Bool hasHealth = false;
	while (token != 0)
	{
		if (_strcmpi(token, "AutoSpawn") == 0)
		{
			if (hasAutoSpawn)
				throw INIException(3,
					"RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d entry for 'AutoSpawn:Yes' or 'AutoSpawn:No' exists multiple times. Please remove one!",
					entry.m_level);
			if (strcmp(token, "AutoSpawn") != 0)
				throw INIException(3,
					"RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d entry for 'AutoSpawn:Yes' or 'AutoSpawn:No' is case sensitive. You specified %s.",
					entry.m_level, token);
			INI::parseBool(ini, instance, &entry.m_autoSpawn, 0);
			hasAutoSpawn = true;
		}
		else if (strcmp(token, "Cost") == 0)
		{
			if (hasCost)
				throw INIException(3,
					"RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d entry for 'Cost' exists multiple times. Please remove one!",
					entry.m_level);
			if (strcmp(token, "Cost") != 0)
				throw INIException(3,
					"RespawnUpdate::iniParseNewRuleForLevel -- RespawnRules Level:%d entry for 'Cost' is case sensitive. You specified %s.",
					entry.m_level, token);
			INI::parseInt(ini, instance, &entry.m_cost, 0);
			hasCost = true;
		}
		else if (strcmp(token, "Time") == 0)
		{
			if (hasTime)
				throw INIException(3,
					"RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d Level:%d entry for 'Cost' exists multiple times. Please remove one!",
					entry.m_level);
			if (strcmp(token, "Time") != 0)
				throw INIException(3,
					"RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d entry for 'Time' is case sensitive. You specified %s.",
					entry.m_level, token);
			INI::parseInt(ini, instance, &entry.m_time, 0);
			hasTime = true;
		}
		else if (strcmp(token, "Health") == 0)
		{
			if (hasHealth)
				throw INIException(3,
					"RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d entry for 'Cost' exists multiple times. Please remove one!",
					entry.m_level);
			if (strcmp(token, "Health") != 0)
				throw INIException(3,
					"RespawnUpdate::iniParseNewRuleForLevel -- RespawnEntry Level:%d entry for 'Health' is case sensitive. You specified %s.",
					entry.m_level, token);
			INI::parseReal(ini, instance, &entry.m_healthFraction, 0);
			hasHealth = true;
		}
		token = ini->getNextTokenOrNull(ini->getSepsColon());
	}
	rules->insert(entry);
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

