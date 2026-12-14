// WaterArea.h: a water area as the map stores it.
#pragma once
#ifndef BFME2_WATERAREA_H
#define BFME2_WATERAREA_H

#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/DataChunk.h"

// What TerrainLogic hands out for a body of water: the water area itself.
// Only rivers answer true to isRiver (the base and standing water share the
// `xor al,al` body); Locomotor applies its RiverModifier only on a river.
class WaterHandle
{
public:
	virtual ~WaterHandle();										// slot 0
	virtual Bool isRiver() const;								// slot 1
};

// A water area as the map stores it: two texture names, a scalar setting and a
// flag. Each setter only notifies through its own virtual change hook when the
// stored value actually changes.
class WaterArea : public WaterHandle
{
public:
	virtual ~WaterArea();										// slot 0
	virtual void onTextureNameChanged();						// slot 2
	virtual void onSecondaryTextureNameChanged();				// slot 3
	virtual void onFlagChanged();								// slot 4
	virtual void onValueChanged();								// slot 5

	void setFlag(Bool flag);
	void setValue(Real value);
	void write(DataChunkOutput *output);
	void setTextureName(const AsciiString &name);
	void setSecondaryTextureName(const AsciiString &name);
	void parse(DataChunkInput &input, DataChunkInfo *info);

private:
	char m_pad04[0x1c];
	AsciiString m_textureName;									// +0x20
	AsciiString m_secondaryTextureName;							// +0x24
	Real m_value;												// +0x28
	Bool m_flag;												// +0x2c
};

#endif
