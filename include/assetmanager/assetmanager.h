// assetmanager.h: the asset manager's registry front end: whether an asset of a
// name is known, and adding a new factory. The ledger spells these as free
// functions; their real names are not recovered.
#pragma once
#ifndef BFME2_ASSETMANAGER_H
#define BFME2_ASSETMANAGER_H

#include "Common/AsciiString.h"

struct BfmeR1025
{
	AsciiString name;
};

class AssetRegistry
{
public:
	bool Render_Obj_Exists_Impl(const char *name);
	void Begin(unsigned int flags);
	void Enable(int flag);
	void Disable(int flag);
};

extern AssetRegistry *TheQ1Receiver;

bool Render_Obj_Exists(const char *name);
char bfmeGo1025F(BfmeR1025 *asset);
void bfmeBeginResourceEnumeration(unsigned int flags);
void bfmeSetReceiverFlag(int flag);
void bfmeClearReceiverFlag(int flag);
void Add_Prototype(void *factory);

#endif
