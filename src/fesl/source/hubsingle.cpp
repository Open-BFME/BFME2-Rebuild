// cl: /O2 /G6 /EHsc- /GS
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O00658160 name-evidence=F
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.

class ServiceHubImpl;

// FUNCTION: BFME2 0x00658160 size=151 name=?createServiceHubImpl@@YAPAVServiceHubImpl@@PAX00000@Z evidence=N:ledger tier=B hypothesis:mm1-file-string-path
// FUNCTION: BFME2 0x00658200 size=6 name=?Rva00658200Get@@YAHXZ evidence=?:placeholder tier=B hypothesis:mm1-neighbour-shared-data
ServiceHubImpl *g_serviceHub;

ServiceHubImpl *getServiceHub()
{
	return g_serviceHub;
}
// FUNCTION: BFME2 0x00658210 size=70 name=?Rva007EB270Shutdown@@YAXXZ evidence=?:placeholder tier=B hypothesis:mm1-neighbour-shared-data
