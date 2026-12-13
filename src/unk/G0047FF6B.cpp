// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G0047FF6B name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
#include "GameLogic/Module/ShareExperienceBehavior.h"
#include "debug/Debug.h"
extern Debug *theDebug;
bool bfmeRva000387C0();
void _bfme_debugRecordCallsite(int kind);

// FUNCTION: BFME2 0x0047FF6B size=71 name=?update@ShareExperienceBehavior@@UAE?AW4UpdateSleepTime@@XZ evidence=N:ledger tier=B hypothesis:mm1-gap-unit
UpdateSleepTime ShareExperienceBehavior::update()
{
	if (bfmeRva000387C0())
	{
		_bfme_debugRecordCallsite(1);
		theDebug->SkipNext();
		(theDebug->CrashBegin(0, 0, 0) << "ShareExperienceBehavior::update").CrashDone(2);
	}
	return UPDATE_SLEEP_FOREVER;
}
