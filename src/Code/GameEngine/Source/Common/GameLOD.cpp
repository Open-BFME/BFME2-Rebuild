// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#include "Common/GameLOD.h"
#include "Common/GameAudio.h"
#include "Common/OptionPreferences.h"
#include "Common/INI.h"
#include "Common/INIException.h"
#include "Common/GlobalData.h"
#include "GameClient/W3DShaderManager.h"
#include "debug/Debug.h"
#include <string.h>
#include <stdio.h>

// The game LOD manager singleton (retail VA 0x00DFE144).
GameLODManager *TheGameLODManager = NULL;

extern AudioManager *TheAudio;
extern Debug *theDebug;
// Defined in W3DShaderManager.cpp.
bool testMinimumRequirements(ChipsetType *videoChipType, CpuType *cpuType, int *cpuFreq, unsigned __int64 *numRAM, float *intBenchIndex, float *floatBenchIndex, float *memBenchIndex);
#define PROFILE_ERROR_LIMIT	0.94f	// fraction of a profiled result needed to get a match
// The crash-report flag (0x000387C0) and the callsite recorder (0x00038790): the map's own identities.
bool bfmeRva000387C0();
void _bfme_debugRecordCallsite(int kind);
// The level names, in retail order (VA 0x00DB95F4, 0x00DB969C, 0x00DB96B0, 0x00DB96B8, 0x00DB96D0). Zero Hour's
// StaticGameLODNames, DynamicGameLODNames, CPUNames and VideoNames (contents read from game.dat: BFME 2's levels and
// chipsets); the two audio level names are BFME 2's own.
const char *StaticGameLODNames[] = { "VeryLow", "Low", "Medium", "High", "UltraHigh", "Custom" };	// read by OptionsMenu.cpp too
// BFME 2's per-option level names (retail .data 0x00DB960C..0x00DB9698, no terminators). The static-LOD field table hands
// them to its ModelLOD/AnimationDetail/EffectsLOD/ShadowLOD/WaterLOD/ShaderLOD/DecalLOD entries, and OptionsMenu's
// option list (VA 0x00DBD120, BfmeEnumTable) pairs each with its label ("ModelLOD", "AnimationLOD", ... "TerrainLOD", "TextureQualityLOD")
// and count; the variable names follow those labels.
const char *ModelLODNames[] = { "Low", "Medium", "High", "UltraHigh" };
const char *AnimationLODNames[] = { "VeryLow", "Low", "Medium", "High", "UltraHigh" };
const char *EffectsLODNames[] = { "VeryLow", "Low", "Medium", "High", "UltraHigh" };
const char *DecalLODNames[] = { "Off", "Low", "High" };
const char *WaterLODNames[] = { "Low", "Medium", "High", "UltraHigh" };
const char *ShadowLODNames[] = { "Off", "Low", "Medium", "High", "UltraHigh" };
const char *TerrainLODNames[] = { "Low", "Medium", "High" };
const char *TextureQualityLODNames[] = { "Low", "Medium", "High" };
const char *ShaderLODNames[] = { "Low", "Medium", "High", "UltraHigh" };
static const char *DynamicGameLODNames[] = { "VeryLow", "Low", "Medium", "High", "VeryHigh" };
static const char *AudioLODNames[] = { "Low", "High" };
static const char *CPUNames[] = { "XX", "P3", "P4", "K7", NULL };
// The chipset names parseLODPreset hands parseIndexList (VA 0x00DB96D0, NULL-terminated).
const char *VideoNames[] =
{
	"<Unknown>",
	"GENERIC_PIXEL_SHADER_1",
	"GEFORCE_5_LOW",
	"GEFORCE_3",
	"_MINIMUM_FOR_LOW_LOD",
	"RADEON_8_AND_9_LOW",
	"GEFORCE_4",
	"GEFORCE_5_MEDIUM",
	"GEFORCE_6_LOW",
	"_MINIMUM_FOR_MEDIUM_LOD",
	"GENERIC_PIXEL_SHADER_2",
	"GEFORCE_5_HIGH",
	"RADEON_9_MEDIUM",
	"RADEON_X_LOW",
	"GEFORCE_6_MEDIUM",
	"RADEON_X1_LOW",
	"RADEON_9_HIGH",
	"RADEON_X_MEDIUM",
	"RADEON_9800",
	"_MINIMUM_FOR_HIGH_LOD",
	"RADEON_X1_MEDIUM",
	"RADEON_X_HIGH",
	"GENERIC_PIXEL_SHADER_3",
	"GEFORCE_6_HIGH",
	"_MINIMUM_FOR_ULTRA_HIGH_LOD",
	"RADEON_X1_HIGH",
	"GEFORCE_7_HIGH",
	NULL
};

static const char *ParticlePriorityNames[] =
{
	"NONE", "ULTRA_HIGH_ONLY", "HIGH_OR_ABOVE", "MEDIUM_OR_ABOVE", "LOW_OR_ABOVE", "VERY_LOW_OR_ABOVE", "ALWAYS_RENDER", NULL
};

// The static-level record table (VA 0x00BE3308), ahead of the dynamic table.
static const FieldParse s_staticGameLODFieldParse[] =
{
	{ "ModelLOD", INI::parseIndexList, ModelLODNames, offsetof(GameLODManager::StaticInfo, m_modelLOD) },
	{ "EffectsLOD", INI::parseIndexList, EffectsLODNames, offsetof(GameLODManager::StaticInfo, m_effectsLOD) },
	{ "MaxParticleCount", INI::parseInt, NULL, offsetof(GameLODManager::StaticInfo, m_maxParticleCount) },
	{ "UseShadowVolumes", INI::parseBool, NULL, offsetof(GameLODManager::StaticInfo, m_useShadowVolumes) },
	{ "UseShadowDecals", INI::parseBool, NULL, offsetof(GameLODManager::StaticInfo, m_useShadowDecals) },
	{ "UseShadowMapping", INI::parseBool, NULL, offsetof(GameLODManager::StaticInfo, m_useShadowMapping) },
	{ "ShadowLOD", INI::parseIndexList, ShadowLODNames, offsetof(GameLODManager::StaticInfo, m_shadowLOD) },
	{ "UseTerrainNormalMap", INI::parseBool, NULL, offsetof(GameLODManager::StaticInfo, m_useTerrainNormalMap) },
	{ "UseDistanceDependantTerrainTextures", INI::parseBool, NULL, offsetof(GameLODManager::StaticInfo, m_useDistanceDependantTerrainTextures) },
	{ "WaterLOD", INI::parseIndexList, WaterLODNames, offsetof(GameLODManager::StaticInfo, m_waterLOD) },
	{ "ShowSoftWaterEdge", INI::parseBool, NULL, offsetof(GameLODManager::StaticInfo, m_showSoftWaterEdge) },
	{ "MaxTankTrackEdges", INI::parseInt, NULL, offsetof(GameLODManager::StaticInfo, m_maxTankTrackEdges) },
	{ "MaxTankTrackOpaqueEdges", INI::parseInt, NULL, offsetof(GameLODManager::StaticInfo, m_maxTankTrackOpaqueEdges) },
	{ "MaxTankTrackFadeDelay", INI::parseInt, NULL, offsetof(GameLODManager::StaticInfo, m_maxTankTrackFadeDelay) },
	{ "ShowProps", INI::parseBool, NULL, offsetof(GameLODManager::StaticInfo, m_showProps) },
	{ "TextureReductionFactor", INI::parseInt, NULL, offsetof(GameLODManager::StaticInfo, m_textureReductionFactor) },
	{ "AnimationDetail", INI::parseIndexList, AnimationLODNames, offsetof(GameLODManager::StaticInfo, m_animationDetail) },
	{ "ShaderLOD", INI::parseIndexList, ShaderLODNames, offsetof(GameLODManager::StaticInfo, m_shaderLOD) },
	{ "ShaderMaterialReplacement", INI::parseBool, NULL, offsetof(GameLODManager::StaticInfo, m_shaderMaterialReplacement) },
	{ "UseHeatEffects", INI::parseBool, NULL, offsetof(GameLODManager::StaticInfo, m_useHeatEffects) },
	{ "DecalLOD", INI::parseIndexList, DecalLODNames, offsetof(GameLODManager::StaticInfo, m_decalLOD) },
	{ "MinParticlePriority", INI::parseIndexList, ParticlePriorityNames, offsetof(GameLODManager::StaticInfo, m_minParticlePriority) },
	{ "MinParticleSkipPriority", INI::parseIndexList, ParticlePriorityNames, offsetof(GameLODManager::StaticInfo, m_minParticleSkipPriority) }
};

// The dynamic-level and audio-level record tables, in retail order (VA 0x00BE3478, 0x00BE34B8). Like Zero Hour's tables they have no
// terminating entry: the dynamic table runs on into the audio table, and the audio table into the zeroed data after it.
static const FieldParse s_dynamicGameLODFieldParse[] =
{
	{ "MinimumFPS", INI::parseInt, NULL, offsetof(GameLODManager::DynamicInfo, m_minFPS) },
	{ "ParticleSkipMask", INI::parseInt, NULL, offsetof(GameLODManager::DynamicInfo, m_particleSkipMask) },
	{ "DebrisSkipMask", INI::parseInt, NULL, offsetof(GameLODManager::DynamicInfo, m_debrisSkipMask) },
	{ "SlowDeathScale", INI::parseReal, NULL, offsetof(GameLODManager::DynamicInfo, m_slowDeathScale) }
};

static const FieldParse s_audioGameLODFieldParse[] =
{
	{ "MaximumAmbientStreams", INI::parseInt, NULL, offsetof(GameLODManager::AudioInfo, m_maximumAmbientStreams) },
	{ "AllowDolby", INI::parseBool, NULL, offsetof(GameLODManager::AudioInfo, m_allowDolby) },
	{ "AllowReverb", INI::parseBool, NULL, offsetof(GameLODManager::AudioInfo, m_allowReverb) }
};
// Generated by gen_repo.py; map snapshot 3a961c89bb620f8aa35d246db3d63678884d99ec6b44f1f8a27ad1a3b46b8d37
// Tier A; object=O0020202B evidence=W flags=align=U;ehform=EH_prolog
// Extent is a hypothesis; only Object VERIFIED establishes recovery.
// Edges: left=unknown-rows right=proven:name
// FUNCTION: BFME2 0x0020200D size=30 name=?newBenchProfile@GameLODManager@@QAEPAUBenchProfile@1@XZ evidence=X:map request (standalone ca6e45a3dd) tier=B hypothesis:mm1-held-object-same-path
GameLODManager::BenchProfile *GameLODManager::newBenchProfile()
{
	if (m_numBenchProfiles < 16)
		return &m_benchProfiles[(++m_numBenchProfiles) - 1];
	return 0;
}

// FUNCTION: BFME2 0x0020202B size=45 name=?newLODPreset@GameLODManager@@QAEPAULODPresetInfo@@W4StaticGameLODLevel@@@Z evidence=N:ledger
LODPresetInfo *GameLODManager::newLODPreset(StaticGameLODLevel index) { if (m_numLevelPresets[index] < 32) return &m_lodPresets[index][(++m_numLevelPresets[index])-1]; return 0; }

// FUNCTION: BFME2 0x00202058 size=492 name=?rva00202058@Rva00202058@@QAEXPAVOptionPreferences@@@Z evidence=?:placeholder
void GameLODManager::rva00202058(OptionPreferences *prefs)
{
	StaticInfo &custom = m_staticInfo[STATIC_GAME_LOD_CUSTOM];
	custom.m_modelLOD = prefs->getModelLOD();
	custom.m_animationDetail = prefs->getAnimationLOD();
	custom.m_effectsLOD = prefs->getEffectsLOD();
	custom.m_useHeatEffects = prefs->getEffectsLOD() >= 2;

	int preset;
	if (prefs->getEffectsLOD() <= 0)
		preset = 0;
	else if (prefs->getEffectsLOD() == 1)
		preset = 1;
	else if (prefs->getEffectsLOD() == 2)
		preset = 2;
	else
		preset = (prefs->getEffectsLOD() != 3) + 3;
	custom.m_maxParticleCount = m_staticInfo[preset].m_maxParticleCount;
	custom.m_minParticlePriority = m_staticInfo[preset].m_minParticlePriority;
	custom.m_minParticleSkipPriority = m_staticInfo[preset].m_minParticleSkipPriority;

	custom.m_useShadowDecals = prefs->getShadowLOD() >= 1 && prefs->getShadowLOD() <= 2;
	custom.m_useShadowVolumes = prefs->getShadowLOD() == 2;
	custom.m_useShadowMapping = prefs->getShadowLOD() >= 3;
	custom.m_shadowLOD = prefs->getShadowLOD();

	custom.m_useTerrainNormalMap = prefs->getTerrainLOD() >= 2;
	custom.m_useDistanceDependantTerrainTextures = prefs->getTerrainLOD() >= 1;

	custom.m_waterLOD = prefs->getWaterLOD();
	custom.m_showSoftWaterEdge = prefs->getWaterLOD() >= 1;

	int trackPreset;
	if (prefs->getTerrainLOD() <= 0)
		trackPreset = 1;
	else
		trackPreset = (prefs->getTerrainLOD() > 1) + 2;
	custom.m_maxTankTrackEdges = m_staticInfo[trackPreset].m_maxTankTrackEdges;
	custom.m_maxTankTrackOpaqueEdges = m_staticInfo[trackPreset].m_maxTankTrackOpaqueEdges;
	custom.m_maxTankTrackFadeDelay = m_staticInfo[trackPreset].m_maxTankTrackFadeDelay;

	int textureReduction;
	if (prefs->Rva002E431EForward() <= 0)
		textureReduction = 2;
	else
		textureReduction = prefs->Rva002E431EForward() <= 1;
	custom.m_textureReductionFactor = textureReduction;
	custom.m_showProps = prefs->getTerrainLOD() >= 1;

	custom.m_shaderLOD = prefs->Rva002E4326Forward();
	custom.m_shaderMaterialReplacement = prefs->Rva002E4326Forward() >= 2;
	custom.m_decalLOD = prefs->Rva002E432EForward();
}

// FUNCTION: BFME2 0x00202244 size=165 name=?rva00202244@Rva00DFE144Globals@@QAEXHPAVOptionPreferences@@@Z evidence=?:placeholder
void GameLODManager::rva00202244(int level, OptionPreferences *out)
{
	StaticInfo &info = m_staticInfo[level];
	out->setSetting(0, info.m_modelLOD);
	out->setSetting(1, info.m_animationDetail);
	out->setSetting(2, info.m_effectsLOD);
	out->setSetting(3, info.m_shadowLOD);
	out->setSetting(4, info.m_useTerrainNormalMap ? 2 : (info.m_useDistanceDependantTerrainTextures != 0));
	out->setSetting(5, info.m_waterLOD);
	int reduction = info.m_textureReductionFactor;
	int textureLOD;
	if (reduction == 2)
		textureLOD = 0;
	else if (reduction == 1)
		textureLOD = 1;
	else
		textureLOD = 2;
	out->setSetting(6, textureLOD);
	out->setSetting(7, info.m_shaderLOD);
	out->setSetting(8, info.m_decalLOD);
}

// FUNCTION: BFME2 0x002022E9 size=707 name=?rva002022E9@Rva00DFE144Globals@@QAEXH@Z evidence=?:placeholder

// FUNCTION: BFME2 0x002025AC size=89 name=?parseDynamicGameLODLevel@INI@@SAXPAV1@PAX1PBX@Z evidence=N:ledger
void INI::parseDynamicGameLODLevel(INI *ini, void *, void *store, const void *)
{
	const char *token = ini->getNextToken();
	for (int level = 0; level < 5; level++) {
		if (_strcmpi(token, DynamicGameLODNames[level]) == 0) {
			*static_cast<int *>(store) = level;
			return;
		}
	}
	throw INIException(3, "invalid GameLODLevel token %s -- expected LOW/MEDIUM/HIGH", token);
}


// FUNCTION: BFME2 0x00202605 size=14 name=?getDynamicGameLODLevelName@GameLODManager@@QAEPBDW4DynamicGameLODLevel@@@Z evidence=N:ledger
const char *GameLODManager::getDynamicGameLODLevelName(DynamicGameLODLevel level) { return DynamicGameLODNames[level]; }

// FUNCTION: BFME2 0x00202613 size=32 name=?rva00202613@Rva00202613@@QAEHM@Z evidence=?:placeholder
int GameLODManager::rva00202613(float fps)
{
	int wanted = (int)fps;
	for (int level = 4; level >= 0; --level)
	{
		if (m_dynamicInfo[level].m_minFPS < wanted)
			return level;
	}
	return 0;
}

// FUNCTION: BFME2 0x00202633 size=69 name=?rva00202633@Rva00202633@@QAEXH@Z evidence=?:placeholder
void GameLODManager::rva00202633(int level)
{
	m_currentMinFPS = 0;
	m_currentParticleSkipMask = m_dynamicInfo[level].m_particleSkipMask;
	m_unk0x1794 = 0;
	m_currentDebrisSkipMask = m_dynamicInfo[level].m_debrisSkipMask;
	m_currentSlowDeathScale = m_dynamicInfo[level].m_slowDeathScale;
}

// FUNCTION: BFME2 0x00202678 size=40 name=?getAudioLODLevelName@GameLODManager@@QAEPBDH@Z evidence=N:ledger
const char *GameLODManager::getAudioLODLevelName(int i) { if (i >= 0 && i < 2) return AudioLODNames[i]; if (i == -1) return "Unknown"; return "?"; }

// FUNCTION: BFME2 0x002026A0 size=20 name=?findAudioLODLevel@GameLODManager@@QBEHXZ evidence=N:ledger
int GameLODManager::findAudioLODLevel() const { return m_cpuFreq >= m_audioLowMHz; }

// FUNCTION: BFME2 0x002026B4 size=19 name=?Rva002026B4Audio@@YAXXZ evidence=?:placeholder
void notifyAudioLODChanged()
{
	if (TheAudio) {
		TheAudio->onAudioLODChanged();
	}
}

// FUNCTION: BFME2 0x002026C7 size=7 name=?get@Rva002026C7ByteField@@QBEEXZ evidence=?:placeholder
unsigned char GameLODManager::get() const
{
	return m_unk0x17AA;
}

// FUNCTION: BFME2 0x002026CE size=6 name=?rva002026CE@Rva002026CE@@QAEPAHXZ evidence=?:placeholder

// FUNCTION: BFME2 0x002026D4 size=101 name=?parseBenchProfile@INI@@SAXPAV1@@Z evidence=N:ledger
void INI::parseBenchProfile(INI *ini)
{
	if (TheGameLODManager)
	{
		GameLODManager::BenchProfile *profile = TheGameLODManager->newBenchProfile();
		if (profile)
		{
			INI::parseIndexList(ini, 0, &profile->m_cpuType, CPUNames);
			INI::parseInt(ini, 0, &profile->m_mhz, 0);
			INI::parseReal(ini, 0, &profile->m_intBenchIndex, 0);
			INI::parseReal(ini, 0, &profile->m_floatBenchIndex, 0);
			INI::parseReal(ini, 0, &profile->m_memBenchIndex, 0);
		}
	}
}

// FUNCTION: BFME2 0x00202739 size=51 name=?rva00202739@Rva00202739@@QAE_NH@Z evidence=?:placeholder
bool GameLODManager::rva00202739(int level)
{
	if (level != -1 && (level == 5 || m_staticLevel != level))
	{
		rva002022E9(level);
		m_staticLevel = level;
		return true;
	}
	return false;
}

// FUNCTION: BFME2 0x0020276C size=36 name=?rva0020276C@Rva0020276C@@QAE_NH@Z evidence=?:placeholder
bool GameLODManager::rva0020276C(int level)
{
	if (level != -1 && m_dynamicLevel != level)
	{
		m_dynamicLevel = level;
		rva00202633(level);
		return true;
	}
	return false;
}

// FUNCTION: BFME2 0x00202790 size=33 name=?rva00202790@Rva00202790@@QAEXH@Z evidence=?:placeholder
void GameLODManager::rva00202790(int level)
{
	if (level >= 0 && level < 2 && m_audioLevel != level)
	{
		m_audioLevel = level;
		notifyAudioLODChanged();
	}
}

// FUNCTION: BFME2 0x002027EA size=864 name=?init@GameLODManager@@QAEXH@Z evidence=N:ledger
void GameLODManager::init(int staticLevel)
{
	INI ini;
	// the settings of each LOD level
	ini.loadFile("Data\\INI\\GameLOD.ini", INI_LOAD_OVERWRITE, NULL);

	// the presets for each known hardware configuration
	ini.loadFile("Data\\INI\\GameLODPresets.ini", INI_LOAD_OVERWRITE, NULL);

	OptionPreferences optionPref;

	Int userSetDetail = optionPref.getStaticGameDetail();
	m_idealDetailLevel = optionPref.getIdealStaticGameDetail();

	// override the custom level with the user's preferences
	if (userSetDetail == STATIC_GAME_LOD_CUSTOM)
		rva00202058(&optionPref);

	// always get this data in case we need it later
	testMinimumRequirements(NULL, &m_cpuType, &m_cpuFreq, &m_numRAM, NULL, NULL, NULL);

	if ((double)m_numRAM / (double)(256 * 1024 * 1024) >= PROFILE_ERROR_LIMIT)
		m_unk0x17AA = TRUE;	// check if they have at least 256 MB

	Int audioLOD = optionPref.getAudioLOD();

	if (m_idealDetailLevel == STATIC_GAME_LOD_UNKNOWN || TheWritableGlobalData->m_unk0x9E4[0] || audioLOD == -1)
	{
		if (m_cpuType == XX || TheWritableGlobalData->m_unk0x9E4[0])
		{
			// need to run the benchmark
			testMinimumRequirements(NULL, NULL, NULL, NULL, &m_unk0x17dc, &m_floatBenchIndex, &m_memBenchIndex);

			if (TheWritableGlobalData->m_unk0x9E4[0])
			{
				// we want to see the numbers, so dump them to a logfile
				FILE *fp = fopen("Benchmark.txt", "w");
				if (fp)
				{
					fprintf(fp, "BenchProfile = %s %d %f %f %f", CPUNames[m_cpuType], m_cpuFreq, m_unk0x17dc, m_floatBenchIndex, m_memBenchIndex);
					fclose(fp);
				}
			}

			m_compositeBenchIndex = m_unk0x17dc + m_floatBenchIndex;

			Int currentLevel = STATIC_GAME_LOD_LOW;
			BenchProfile *prof = m_benchProfiles;
			m_cpuType = P3;		// assume lowest spec
			m_cpuFreq = 1000;	// assume lowest spec
			for (Int k = 0; k < m_numBenchProfiles; k++)
			{
				// check if we're within 6% of the performance of this cpu profile
				if (m_unk0x17dc / prof->m_intBenchIndex >= PROFILE_ERROR_LIMIT
					&& m_floatBenchIndex / prof->m_floatBenchIndex >= PROFILE_ERROR_LIMIT
					&& m_memBenchIndex / prof->m_memBenchIndex >= PROFILE_ERROR_LIMIT)
				{
					for (Int i = STATIC_GAME_LOD_HIGH; i >= STATIC_GAME_LOD_LOW; i--)
					{
						LODPresetInfo *preset = &m_lodPresets[i][0];	// first preset at this LOD level
						for (Int j = 0; j < m_numLevelPresets[i]; j++)
						{
							if (prof->m_cpuType == preset->m_cpuType && (Real)prof->m_mhz / (Real)preset->m_mhz >= PROFILE_ERROR_LIMIT)
							{
								currentLevel = i;
								m_cpuType = prof->m_cpuType;
								m_cpuFreq = prof->m_mhz;
								break;
							}
							preset++;	// skip to next preset
						}
						if (currentLevel >= i)
							break;	// a higher level than the remaining presets is already found
					}
				}
				prof++;
			}
		}	// finding the equivalent of an unknown cpu
	}	// finding the data needed to determine m_idealDetailLevel

	if (staticLevel == STATIC_GAME_LOD_UNKNOWN)
		rva00202739(userSetDetail);

	if (audioLOD == -1)
	{
		audioLOD = findAudioLODLevel();
		optionPref.setAudioLOD(audioLOD);
		optionPref.write();
	}
	rva00202790(audioLOD);
}

// FUNCTION: BFME2 0x00202B6C size=70 name=?rva00202B6C@Rva00202B6C@@QAEHVAsciiString@@@Z evidence=?:placeholder
int GameLODManager::rva00202B6C(AsciiString name)
{
	for (int index = 0; index < 6; index++) {
		if (name.compareNoCase(StaticGameLODNames[index]) == 0)
			return index;
	}
	return -1;
}

// FUNCTION: BFME2 0x00202BB2 size=126 name=?Rva00202BB2Parse@@YAXPAVINI@@@Z evidence=?:placeholder
void Rva00202BB2Parse(INI *ini)
{
	AsciiString name;
	name.set(ini->getNextToken(0));
	if (TheGameLODManager)
	{
		int index = TheGameLODManager->rva00202B6C(name);
		if (index != -1)
			ini->initFromINI(&TheGameLODManager->m_staticInfo[index], s_staticGameLODFieldParse);
	}
}

// FUNCTION: BFME2 0x00202C30 size=70 name=?getStaticGameLODIndex@GameLODManager@@QAEHVAsciiString@@@Z evidence=N:ledger
int GameLODManager::getStaticGameLODIndex(AsciiString name)
{
	for (int index = 0; index < 5; index++) {
		if (name.compareNoCase(DynamicGameLODNames[index]) == 0)
			return index;
	}
	return -1;
}


// FUNCTION: BFME2 0x00202C76 size=130 name=?getAudioLODIndex@GameLODManager@@QAEHABVAsciiString@@@Z evidence=N:ledger
Int GameLODManager::getAudioLODIndex(const AsciiString &name)
{
	for (Int index = 0; index < 2; index++)
	{
		if (name.compareNoCase(AudioLODNames[index]) == 0)
			return index;
	}

	if (bfmeRva000387C0())
	{
		_bfme_debugRecordCallsite(1);
		theDebug->SkipNext();
		(theDebug->CrashBegin(0, 0, 0) << "GameLODManager::getAudioLODIndex - Invalid LOD name '" << name << "'").CrashDone(2);
	}
	return -1;
}

// FUNCTION: BFME2 0x00202E23 size=226 name=?parseLODPreset@INI@@SAXPAV1@@Z evidence=N:ledger
void INI::parseLODPreset(INI *ini)
{
	AsciiString name;
	name.set(ini->getNextToken(0));
	if (TheGameLODManager)
	{
		int level = TheGameLODManager->rva00202B6C(name);
		if (level != -1)
		{
			LODPresetInfo *preset = TheGameLODManager->newLODPreset((StaticGameLODLevel)level);
			if (preset)
			{
				INI::parseIndexList(ini, 0, &preset->m_cpuType, CPUNames);
				INI::parseInt(ini, 0, &preset->m_mhz, 0);
				INI::parseIndexList(ini, 0, &preset->m_videoType, VideoNames);
				INI::parseInt(ini, 0, &preset->m_unk0x14, 0);
				INI::parseInt(ini, 0, &preset->m_memory, 0);
				INI::parseInt(ini, 0, &preset->m_xResolution, 0);
				INI::parseInt(ini, 0, &preset->m_yResolution, 0);
			}
		}
	}
}

// FUNCTION: BFME2 0x00202F05 size=133 name=?parseStaticGameLODDefinition@INI@@SAXPAV1@@Z evidence=N:ledger
void INI::parseStaticGameLODDefinition(INI *ini)
{
	AsciiString name;
	name.set(ini->getNextToken());

	if (TheGameLODManager)
	{
		Int index = TheGameLODManager->getStaticGameLODIndex(name);
		if (index != -1)
			ini->initFromINI(&TheGameLODManager->m_dynamicInfo[index], s_dynamicGameLODFieldParse);
	}
}

// FUNCTION: BFME2 0x00202F8A size=153 name=?parseAudioLODDefinition@INI@@SAXPAV1@@Z evidence=N:ledger
void INI::parseAudioLODDefinition(INI *ini)
{
	AsciiString name;
	const char *token = ini->getNextToken();
	name.set(token);

	if (TheGameLODManager)
	{
		Int index = TheGameLODManager->getAudioLODIndex(name);
		if (index == -1)
			throw INIException(8, "Unknown Audio LOD level '%s'", token);
		ini->initFromINI(&TheGameLODManager->m_audioInfo[index], s_audioGameLODFieldParse);
	}
}

// FUNCTION: BFME2 0x00203288 size=572 name=?findStaticLODLevel@GameLODManager@@QAE?AW4StaticGameLODLevel@@XZ evidence=N:ledger

