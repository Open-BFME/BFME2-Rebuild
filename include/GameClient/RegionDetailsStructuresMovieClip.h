// Strategic HUD region details: the structures panel and its Impl.
#pragma once

#include "Apt/AptRef.h"
#include "Common/AsciiString.h"
#include "Common/UnicodeString.h"
#include "GameClient/AptCallbackAdders.h"

class Image;

namespace StrategicHUD
{
// The panel owns its Impl. Its four notification slots are told when the
// mouse rolls over or out of the region fortress portrait and type image.
class RegionDetailsStructuresMovieClip
{
public:
	class Impl;

	RegionDetailsStructuresMovieClip(int level, const AsciiString &name, int iconSlotCount, int iconSlotBase);
	virtual ~RegionDetailsStructuresMovieClip();
	virtual void OnRegionFortressRollOver();
	virtual void OnRegionFortressRollOut();
	virtual void OnRegionFortressTypeRollOver();
	virtual void OnRegionFortressTypeRollOut();

	int GetIconSlotCount() const;
	bool IsBuildingNameShown() const;
	bool IsRegionFortressIconVisible() const;
	const Image *GetRegionFortressPortrait() const;
	const Image *GetRegionFortressTypeImage() const;

	void HideBuildingName();
	void SetRegionFortressIconVisibility(bool visible);
	void SetRegionFortressPortrait(const Image *image);
	void SetRegionFortressTypeImage(const Image *image);
	void ShowBuildingName(const UnicodeString &name);

private:
	Impl *m_impl;	// +0x04, owned
};

class RegionDetailsStructuresMovieClip::Impl
{
public:
	class IconSlot;

	Impl(RegionDetailsStructuresMovieClip *owner, int level, const AsciiString &name, int iconSlotCount, int iconSlotBase);
	~Impl();

	void OnRegionFortressRollOver(const char *path);
	void HideBuildingName();
	void SetRegionFortressIconVisibility(bool visible);
	void SetRegionFortressPortrait(const Image *image);
	void SetRegionFortressTypeImage(const Image *image);
	void ShowBuildingName(const UnicodeString &name);

	RegionDetailsStructuresMovieClip *m_owner;		// +0x00
	int m_level;									// +0x04
	AsciiString m_name;								// +0x08
	int m_iconSlotBase;								// +0x0C
	AptCommandMapAdder m_commands;					// +0x10
	AptCallbackAdders m_images;						// +0x1C
	AptCustomRenderAdder m_renders;					// +0x28
	_STL::vector<AptRef<IconSlot> > m_iconSlots;	// +0x34
	UnicodeString m_buildingName;					// +0x40
	const Image *m_regionFortressPortrait;			// +0x44
	const Image *m_regionFortressTypeImage;			// +0x48
	bool m_buildingNameShown;						// +0x4C
	bool m_regionFortressIconVisible;				// +0x4D
};

// Sets the building-name text field of the panel at LEVEL named NAME.
void SetBuildingNameString(int level, const AsciiString &name, const UnicodeString &text);

typedef char RegionDetailsStructuresMovieClip_size[(sizeof(RegionDetailsStructuresMovieClip) == 8) ? 1 : -1];
typedef char RegionDetailsStructuresMovieClip_Impl_size[(sizeof(RegionDetailsStructuresMovieClip::Impl) == 0x50) ? 1 : -1];
}
