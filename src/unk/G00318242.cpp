// cl: /O1
#include "GameLogic/GlobalWeatherSystem.h"
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00318242 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00318242 size=122 name=?Rva00318242_ParseNamedReal@INI@@SAXPAV1@PAX1PBX@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003182BC size=17 name=?rva003182BC@Rva003182BC@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003182CD size=20 name=?rva003182CD@GlobalWeatherSystem@@QAEEXZ evidence=S:strong (caller-this) tier=B hypothesis:mm1-gap-unit
unsigned char GlobalWeatherSystem::rva003182CD()
{
	if (m_currentWeather >= 0 && m_currentWeather < 5)
		return m_weather[m_currentWeather].m_hasLightning;
	return 0;
}
// FUNCTION: BFME2 0x003182E1 size=14 name=?rva003182E1@Rva003182BC@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x003182EF size=4 name=?get@Rva003182EFConst@@SAHXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00318333 size=247 name=?rva00318333@GlobalWeatherSystem@@QAEXPAVObject@@_N@Z evidence=P:provisional (wb-file) tier=B hypothesis:mm1-gap-unit
