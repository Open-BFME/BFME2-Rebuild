// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00238895 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "Common/GameType.h"

// The frame-rate globals defined in GameCommon.cpp.
extern Int BfmeLogicFramesPerSecond;
extern Int BfmeClientFramesPerSecond;
extern Real g_parseDurationMsecScale;
extern Real MSEC_PER_LOGICFRAME_REAL;
extern Real LOGICFRAMES_PER_SECONDS_REAL;
extern Real g_secondsPerLogicFrame;
extern Real MSEC_PER_CLIENTFRAME_REAL;
extern Real BfmeClientFramesPerMillisecond;
extern Real CLIENTFRAMES_PER_SECOND_REAL;
extern Real SECONDS_PER_CLIENTFRAME_REAL;

// Sets the logic and client frame rates. Both are at least one, the client
// rate never drops below the logic rate and is capped at six times it.
// FUNCTION: BFME2 0x00238895 size=191 name=?Rva00238895SetFrameRates@@YAXHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva00238895SetFrameRates(Int logicFPS, Int clientFPS)
{
	if (logicFPS < 1)
		logicFPS = 1;
	if (clientFPS < 1)
		clientFPS = 1;
	if (clientFPS < logicFPS)
		clientFPS = logicFPS;
	if (clientFPS / logicFPS > 6)
		clientFPS = logicFPS * 6;

	BfmeLogicFramesPerSecond = logicFPS;
	BfmeClientFramesPerSecond = clientFPS;
	g_parseDurationMsecScale = (Real)BfmeLogicFramesPerSecond * 0.001f;
	MSEC_PER_LOGICFRAME_REAL = 1000.0f / (Real)BfmeLogicFramesPerSecond;
	LOGICFRAMES_PER_SECONDS_REAL = (Real)BfmeLogicFramesPerSecond;
	g_secondsPerLogicFrame = 1.0f / LOGICFRAMES_PER_SECONDS_REAL;
	MSEC_PER_CLIENTFRAME_REAL = 1000.0f / (Real)BfmeClientFramesPerSecond;
	BfmeClientFramesPerMillisecond = (Real)BfmeClientFramesPerSecond * 0.001f;
	CLIENTFRAMES_PER_SECOND_REAL = (Real)BfmeClientFramesPerSecond;
	SECONDS_PER_CLIENTFRAME_REAL = 1.0f / CLIENTFRAMES_PER_SECOND_REAL;
}
