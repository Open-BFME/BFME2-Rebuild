// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once
#ifndef BFME2_TEXTURES_MATERIAL_AND_SHADER_BOOKING_STRUCT_H
#define BFME2_TEXTURES_MATERIAL_AND_SHADER_BOOKING_STRUCT_H

#include "WW3D2/MeshMatDescClass.h"

struct Textures_Material_And_Shader_Booking_Struct
{
	Textures_Material_And_Shader_Booking_Struct() : AddedTypeCount(0) {}
	bool Add_Textures_Material_And_Shader(TextureAsset *textures, VertexMaterialClass *material, ShaderClass shader);

private:
	enum { MAX_ADDED_TYPE_COUNT = 64 };
	TextureAsset AddedTextures[MeshMatDescClass::MAX_TEX_STAGES][MAX_ADDED_TYPE_COUNT];
	VertexMaterialClass *AddedMaterials[MAX_ADDED_TYPE_COUNT];
	ShaderClass AddedShaders[MAX_ADDED_TYPE_COUNT];
	unsigned int AddedTypeCount;
};

#endif
