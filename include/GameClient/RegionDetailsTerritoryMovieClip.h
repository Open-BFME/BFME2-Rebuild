#pragma once

#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

class Image;

namespace StrategicHUD
{
bool GetBonusTypeFromParam(const char *parameters, int *bonusType);

// The territory panel of the region details screen. The public object only
// owns its implementation; the destructor frees it.
class RegionDetailsTerritoryMovieClip
{
public:
	class Impl;

	RegionDetailsTerritoryMovieClip(unsigned int level, const AsciiString &name);
	virtual ~RegionDetailsTerritoryMovieClip();

private:
	Impl *m_impl;
};

class RegionDetailsTerritoryMovieClip::Impl
{
public:
	Impl(unsigned int level, const AsciiString &name);
	~Impl();

	void rva005F191E(const Image *image);
	void SetTerritoryName(const UnicodeString &name);
	void SetTerritoryDescription(const UnicodeString &description);

private:
	unsigned int m_level;                  // +0x00
	AsciiString m_name;                    // +0x04
	AptCommandMapAdder m_commands;         // +0x08
	AptCallbackAdders m_images;            // +0x14
	UnicodeString m_territoryName;         // +0x20
	UnicodeString m_territoryDescription;  // +0x24
	const Image *m_territoryImage;         // +0x28
	int m_bonusValues[6];                  // +0x2C, one per bonus type
	int m_rolledOverBonus;                 // +0x44, starts at -1
};

typedef char RegionDetailsTerritoryMovieClip_size[(sizeof(RegionDetailsTerritoryMovieClip) == 8) ? 1 : -1];
typedef char RegionDetailsTerritoryMovieClip_Impl_size[(sizeof(RegionDetailsTerritoryMovieClip::Impl) == 0x48) ? 1 : -1];
}
