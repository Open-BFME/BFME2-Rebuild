// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00477003 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00477003 size=149 name=??0HordeTransportContain@@QAE@PAVThing@@PBVModuleData@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
#include "GameLogic/Module/HordeTransportContain.h"

HordeTransportContain::HordeTransportContain(Thing *thing, const ModuleData *moduleData)
	: TransportContain(thing, moduleData)
{
	m_unk0x120 = -1000;
	m_unk0x124 = false;
}
