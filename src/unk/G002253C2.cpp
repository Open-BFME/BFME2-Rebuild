// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G002253C2 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// platformsdk
#include <windows.h>
#include <string.h>


void setClearAllocations();
void Rva000308B0Clear();
void Rva000308E0AddHeap(unsigned int heapId, unsigned int size);

// FUNCTION: BFME2 0x002253C2 size=158 name=?Rva002253C2Init@@YAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva002253C2Init()
{
	char *commandLine = _strlwr(GetCommandLineA());
	bool zeroFill = commandLine != 0 && strstr(commandLine, "-zerofillmemory") != 0 && strstr(commandLine, "--zerofillmemory") == 0;

	Rva000308B0Clear();

	if (commandLine != 0)
	{
		if (zeroFill)
			setClearAllocations();
		strstr(commandLine, " -poolbigblocks");
		strstr(commandLine, " -bigmemorysentinals");
	}

	Rva000308E0AddHeap(0, 0x10000000);
	Rva000308E0AddHeap('init', 0x3000000);
	Rva000308E0AddHeap('asst', 0x10000000);
	Rva000308E0AddHeap('str', 0x3000000);
}
