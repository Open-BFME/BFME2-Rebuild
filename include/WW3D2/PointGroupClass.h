// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// PointGroupClass.h: WW3D2's renderer for groups of points (Zero Hour's pointgr.h; BFME 2 keeps its layout).
// Target facts (retail game.dat): constructor 0x00178E50 stores the table 0x00BD4E94 at +0, nulls the six shared
// arrays at +0x4..+0x18 and the point count +0x1C, clears the frame log2 byte +0x20 and the texture +0x24, copies the
// additive sprite preset into the shader +0x28, clears the mode +0x2C and flags +0x30 and sets the defaults: size
// +0x34 = 0, colour +0x38..+0x40 = (1, 1, 1), alpha +0x44 = 1, orientation +0x48 and frame +0x49 = 0, view-plane
// rectangle +0x4C..+0x58 = 0. The accessors 0x00178FA0..0x00179160 read and write those fields.
#pragma once
#ifndef BFME2_POINTGROUPCLASS_H
#define BFME2_POINTGROUPCLASS_H

#include "WW3D2/ShaderClass.h"
#include "WW3D2/TextureAsset.h"
#include "WWMath/Vector3.h"
#include "WWMath/Vector4.h"

inline bool operator==(const Vector4 &a, const Vector4 &b)
{
	return (a[0] == b[0]) && (a[1] == b[1]) && (a[2] == b[2]) && (a[3] == b[3]);
}

#include "WWLib/vector.h"

class RenderInfoClass;
class Vector2;
class VertexMaterialClass;
template <class T> class ShareBufferClass;

class PointGroupClass
{
public:
	enum PointModeEnum
	{
		TRIS,			// each point is a triangle
		QUADS,			// each point is a quad formed out of two triangles
		SCREENSPACE		// each point is a triangle placed to affect certain pixels
	};

	enum FlagsType
	{
		TRANSFORM,		// transform points with the modelview matrix (world-space points)
		BILLBOARD		// face the camera (Zero Hour keeps this in a separate bool)
	};

	PointGroupClass();									// 0x00178E50
	virtual ~PointGroupClass();

	void Set_Point_Size(float size);
	float Get_Point_Size();
	void Set_Point_Color(Vector3 color);
	void Set_Point_Mode(PointModeEnum mode);
	void Set_Arrays(ShareBufferClass<Vector3> *locs, ShareBufferClass<Vector4> *diffuse = 0, ShareBufferClass<unsigned int> *apt = 0, ShareBufferClass<float> *sizes = 0, ShareBufferClass<unsigned char> *orientations = 0, ShareBufferClass<unsigned char> *frames = 0, int active_point_count = -1, float vpxmin = 0.0f, float vpymin = 0.0f, float vpxmax = 0.0f, float vpymax = 0.0f);
	void Set_Point_Alpha(float alpha);
	void Render(RenderInfoClass &rinfo, int unk = 0);
	Vector3 Get_Point_Color();
	void Set_Point_Orientation(unsigned char orientation);
	unsigned char Get_Point_Orientation();
	void Set_Point_Frame(unsigned char frame);
	unsigned char Get_Point_Frame();
	void Set_Flag(FlagsType flag, bool onoff);
	int Get_Flag(FlagsType flag);
	void Set_Billboard(bool onoff);
	int Get_Billboard();
	unsigned char Get_Frame_Row_Column_Count_Log2();
	void Set_Frame_Row_Column_Count_Log2(unsigned char frccl2);
	int Get_Polygon_Count();
	void prepare_shader();

	void Set_Texture(const TextureAsset &texture);
	TextureAsset Get_Texture() const;
	void Set_Shader(ShaderClass shader);
	ShaderClass Get_Shader();

	// Zero Hour's Update_Arrays, split by BFME 2 into the vertex-count, location, UV and diffuse passes.
	void Update_Arrays(Vector3 *point_loc, Vector4 *point_diffuse, float *point_size, unsigned char *point_orientation, unsigned char *point_frame, int active_points, int total_points, int *vnum, int unk);
	void Get_Active_Arrays(Vector3 **point_loc, Vector4 **point_diffuse, float **point_size, unsigned char **point_orientation, unsigned char **point_frame);
	void updatePoolSizes(int active_points, int total_points, int *vnum);
	void Update_Vertex_Locations(Vector3 *point_loc, float *point_size, unsigned char *point_orientation, int active_points);
	void Update_Vertex_UVs(unsigned char *point_frame, int active_points, int unk);
	void Update_Vertex_Diffuse(Vector4 *point_diffuse, int active_points);

	// Build and destroy the shared orientation and frame tables, index buffers and material.
	static void _Init();
	static void _Shutdown();

protected:
	ShareBufferClass<Vector3> *PointLoc;				// +0x04
	ShareBufferClass<Vector4> *PointDiffuse;			// +0x08
	ShareBufferClass<unsigned int> *APT;				// +0x0C active point table
	ShareBufferClass<float> *PointSize;					// +0x10
	ShareBufferClass<unsigned char> *PointOrientation;	// +0x14
	ShareBufferClass<unsigned char> *PointFrame;		// +0x18
	int PointCount;										// +0x1C
	unsigned char FrameRowColumnCountLog2;				// +0x20 never above 4
	TextureAsset Texture;								// +0x24
	ShaderClass Shader;									// +0x28
	PointModeEnum PointMode;							// +0x2C
	unsigned int Flags;									// +0x30
	float DefaultPointSize;								// +0x34
	Vector3 DefaultPointColor;							// +0x38
	float DefaultPointAlpha;							// +0x44
	unsigned char DefaultPointOrientation;				// +0x48
	unsigned char DefaultPointFrame;					// +0x49
	float VPXMin;										// +0x4C
	float VPYMin;										// +0x50
	float VPXMax;										// +0x54
	float VPYMax;										// +0x58
	bool Billboard;										// +0x5C

private:
	// Vertex location offsets for every orientation, and UVs for every frame-table size.
	static Vector3 _TriVertexLocationOrientationTable[256][3];
	static Vector3 _QuadVertexLocationOrientationTable[256][4];
	static Vector2 *_TriVertexUVFrameTable[5];
	static Vector2 *_QuadVertexUVFrameTable[5];
	static VertexMaterialClass *PointMaterial;

	// Static arrays for intermediate calculations (never resized down, only up).
	static VectorClass<Vector3> compressed_loc;			// point locations compressed by the APT
	static VectorClass<Vector4> compressed_diffuse;		// point colours compressed by the APT
	static VectorClass<float> compressed_size;			// point sizes compressed by the APT
	static VectorClass<unsigned char> compressed_orient;	// point orientations compressed by the APT
	static VectorClass<unsigned char> compressed_frame;	// point frames compressed by the APT
	static VectorClass<Vector3> transformed_loc;			// transformed point locations
};

#endif
