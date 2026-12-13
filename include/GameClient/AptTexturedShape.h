// The textured Apt shape and its texture-space transform.
#pragma once
#ifndef BFME2_APT_TEXTURED_SHAPE_H
#define BFME2_APT_TEXTURED_SHAPE_H

#include "Common/GameType.h"
#include "WW3D2/TextureBaseClass.h"
#include "WWMath/Vector2.h"

// A shape painted with a texture; only the members the texture scaling touches are declared.
class AptTexturedShape
{
public:
	void scaleTransformToTexture(const TextureBaseClass *texture);

private:
	Int m_unknown[5];
	Bool m_unknownFlag[1];
	Bool m_transformScaled;
	Bool m_unknownPad[6];
	Vector2 m_transform[3];
};

#endif
