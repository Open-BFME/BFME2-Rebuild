// LivingWorldRegionEffectsManager.h: visual region highlight and color state for War of the Ring maps.
#pragma once
#ifndef BFME2_LIVINGWORLDREGIONEFFECTSMANAGER_H
#define BFME2_LIVINGWORLDREGIONEFFECTSMANAGER_H

#include <stddef.h>
#include <map>
#include "Common/AsciiString.h"
#include "Common/RGBColor.h"
#include "Common/Vector.h"

class LivingWorldRegion;
class GameInfoOwned;
class RenderObjClass;
class SplineEffect;

class LivingWorldSplineEffects
{
public:
	void startEffect(const AsciiString &effect, Bool clearOnCompletion);
	void stopEffect(const AsciiString &effect, Bool clearSubObjects);
	void enableSubObject(const AsciiString &effect, const AsciiString &subObject, Bool enable);
	void setSubObjectColor(const AsciiString &effect, const AsciiString &subObject, const RGBColor &color);
	void removeRenderObjects();

private:
	_STL::map<AsciiString, SplineEffect *> m_effects;
};

class RegionColorProvider
{
public:
	virtual ~RegionColorProvider();
	virtual RGBColor *getRegionColor(RGBColor *out, const LivingWorldRegion *region) = 0;
};

class LivingWorldRegionEffectsManager
{
public:
	explicit LivingWorldRegionEffectsManager(const AsciiString &name);
	~LivingWorldRegionEffectsManager();

	virtual void rva003EF13E(int a, int b, int c);

	RGBColor *getRegionColor(RGBColor *out, const LivingWorldRegion *region);
	void clearRegionEffects(LivingWorldRegion *region);
	void showFilledOwnership(LivingWorldRegion *region, const RGBColor &color);
	void hideFilledOwnership(LivingWorldRegion *region);
	void rva003EE89E(LivingWorldRegion *region, const RGBColor *color);
	void rva003EE8D8(LivingWorldRegion *region);
	void hideHomeRegionHighlight(LivingWorldRegion *region);
	void showRegionSelection(LivingWorldRegion *region);
	void hideRegionSelection(LivingWorldRegion *region);
	void removeRenderObjects();
	void showMouseoutEffect(LivingWorldRegion *region, const RGBColor &color);
	void showMouseoverEffect(LivingWorldRegion *region, const RGBColor &color);
	void hideMouseoverEffect(LivingWorldRegion *region);
	void setMouseoutRegion(LivingWorldRegion *region, const RGBColor &color);
	void setMouseoverRegion(LivingWorldRegion *region, const RGBColor &color);
	void resetRegionBorders(const _STL::vector<LivingWorldRegion *> *regions);
	void refreshMouseoverColor(const RGBColor &color);
	void setMouseoutRegion(LivingWorldRegion *region);
	void setMouseoverRegion(LivingWorldRegion *region);
	void rva003EEF38(const _STL::vector<LivingWorldRegion *> *regions);
	void rva003EF008();
	void rva003EF041();
	void SyncRegion(int region);
	void unhighlightRegions(const _STL::vector<LivingWorldRegion *> *regions);
	void applySavedRegionColors(const GameInfoOwned *saved);

	RenderObjClass *m_unk04;
	LivingWorldSplineEffects m_effects;
	LivingWorldRegion *m_mouseoverRegion;
	unsigned char m_unk0x18[0x38 - 0x18];
	RGBColor m_selectableColor;
	int m_colorMode;
	RegionColorProvider *m_colorProvider;
};
typedef char LivingWorldRegionEffectsMapOffset[offsetof(LivingWorldRegionEffectsManager, m_effects) == 0x08 ? 1 : -1];
typedef char LivingWorldRegionEffectsMouseoverOffset[offsetof(LivingWorldRegionEffectsManager, m_mouseoverRegion) == 0x14 ? 1 : -1];
typedef char LivingWorldRegionEffectsColorOffset[offsetof(LivingWorldRegionEffectsManager, m_selectableColor) == 0x38 ? 1 : -1];
typedef char LivingWorldRegionEffectsModeOffset[offsetof(LivingWorldRegionEffectsManager, m_colorMode) == 0x44 ? 1 : -1];
typedef char LivingWorldRegionEffectsProviderOffset[offsetof(LivingWorldRegionEffectsManager, m_colorProvider) == 0x48 ? 1 : -1];

#endif
