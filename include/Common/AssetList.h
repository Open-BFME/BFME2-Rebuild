// AssetList.h: the collector that the GetAssetList walks of modules, FX and templates add names to.
// Target fact: its only known member is the stream insertion of a name (retail's shared body 0x0006C950).
#pragma once
#ifndef BFME2_ASSET_LIST_H
#define BFME2_ASSET_LIST_H

#include "Common/AsciiString.h"

struct AssetList
{
	AssetList &operator<<(const AsciiString &name);
};

#endif
