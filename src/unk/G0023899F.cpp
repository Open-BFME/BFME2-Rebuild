// cl: /O1
#include "Common/AudioSettings.h"
#include "Common/INI.h"
#include "Common/INI/FieldParse.h"
#include "Common/AsciiString.h"
#include "Common/INIException.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0023899F name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x0023899F size=193 name=?Rva0023899FParse@@YAXPAVINI@@HPAH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void parseGameDifficulty(INI *ini, int, int *difficulty)
{
	AsciiString token = ini->getNextAsciiString();
	if (token.compare("EASY") == 0)
		*difficulty = 0;
	else if (token.compare("NORMAL") == 0)
		*difficulty = 1;
	else if (token.compare("HARD") == 0)
		*difficulty = 2;
	else if (token.compare("BRUTAL") == 0)
		*difficulty = 3;
	else
		throw INIException(3, "invalid GameDifficulty data: should be one of (EASY, NORMAL, HARD, BRUTAL)");
}
// FUNCTION: BFME2 0x00238A61 size=85 name=?rva00238A61@Rva00238A61@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
static const FieldParse s_audioSettingsFieldParse[] =
{
	{ "AudioRoot", INI::parseAsciiString, 0, 0x50 },
	{ "SoundsFolder", INI::parseAsciiString, 0, 0x4 },
	{ "MusicFolder", INI::parseAsciiString, 0, 0x8 },
	{ "StreamingFolder", INI::parseAsciiString, 0, 0xC },
	{ "AmbientStreamFolder", INI::parseAsciiString, 0, 0x10 },
	{ "SoundsExtension", INI::parseAsciiString, 0, 0x14 },
	{ "MusicScriptLibraryName", INI::parseAsciiString, 0, 0x18 },
	{ "DefaultSoundVolume", INI::parsePercentToReal, 0, 0x1C },
	{ "DefaultVoiceVolume", INI::parsePercentToReal, 0, 0x20 },
	{ "DefaultMusicVolume", INI::parsePercentToReal, 0, 0x24 },
	{ "DefaultMovieVolume", INI::parsePercentToReal, 0, 0x2C },
	{ "DefaultAmbientVolume", INI::parsePercentToReal, 0, 0x28 },
	{ "VoiceMoveToCampMaxCampnessAtStartPoint", INI::parseUnsignedInt, 0, 0x44 },
	{ "VoiceMoveToCampMinCampnessAtEndPoint", INI::parseUnsignedInt, 0, 0x48 },
	{ "MinDelayBetweenEnterStateVoiceMS", INI::parseDurationUnsignedInt, 0, 0x4C },
	{ 0, 0, 0, 0 }
};

// FUNCTION: BFME2 0x00238AB6 size=17 name=?buildFieldParse@Rva00238AB6@@SAXAAVMultiIniFieldParse@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void AudioSettings::buildFieldParse(MultiIniFieldParse &parse)
{
	parse.add(s_audioSettingsFieldParse, 0);
}
// FUNCTION: BFME2 0x00238C27 size=13 name=?length@Rva00238C34@@QBEHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
