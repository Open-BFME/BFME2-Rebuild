// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Render2DClass.h: batched 2D screen-space quad/line/triangle renderer.
#pragma once
#ifndef BFME2_RENDER2DCLASS_H
#define BFME2_RENDER2DCLASS_H

#include <stddef.h>
#include <vector>

#include "WWMath/RectClass.h"
#include "WWMath/Vector2.h"
#include "WWMath/Vector3.h"
#include "WW3D2/TextureBaseClass.h"

struct Render2DCharElement
{
	unsigned short Value;
};

typedef char Render2DCharElementSize[(sizeof(Render2DCharElement) == 2) ? 1 : -1];

class Render2DRawArray
{
public:
	Render2DRawArray();
	~Render2DRawArray();

	void Reset_Active();
	Render2DCharElement *Add(int count);
	Render2DCharElement *At(unsigned int index);
	unsigned int Count() const { return ActiveCount; }

	Render2DCharElement *Data;
	unsigned int Size;
	unsigned int ActiveCount;
	int GrowthStep;
};

typedef char Render2DRawArraySize[(sizeof(Render2DRawArray) == 0x10) ? 1 : -1];

class Render2DClass
{
public:
	enum ShaderMode
	{
		SHADER_OPAQUE = 0,
		SHADER_ADDITIVE = 1,
		SHADER_ALPHA = 2,
		SHADER_GRAYSCALE_ALPHA = 3,
		SHADER_GRAYSCALE_OPAQUE = 4,
		SHADER_ALPHATEST_OPAQUE = 5,
		SHADER_FONT = 6,
		SHADER_COUNT = 7
	};

	struct Vertex
	{
		Vector3 Position;
		int NextRun;
		int IndexStart;
		int IndexCount;
		unsigned long Color;
		float U;
		float V;
		float U2;
		float V2;
	};

	class VertexArray
	{
	public:
		VertexArray();
		~VertexArray();

		void Reset_Active();
		Vertex *Add(int count);
		Vertex &operator[](unsigned int index);
		unsigned int Count() const { return ActiveCount; }

		Vertex *Data;
		unsigned int Size;
		unsigned int ActiveCount;
		int GrowthStep;
	};

	class Batch
	{
	public:
		Batch() {}
		Batch(const Batch &other);
		Batch &operator=(const Batch &other);

		TextureBaseClass Texture;
		int FirstVertex[SHADER_COUNT];
		int FirstIndex[SHADER_COUNT];
		int LastVertex[SHADER_COUNT];
		int IndexCount[SHADER_COUNT];
	};

	Render2DClass();
	~Render2DClass();

	void Reset();
	void Render();
	void Render_Unbatched();

	void Set_Coordinate_Range(const RectClass &range);
	void Enable_Texturing(bool b) { IsTextured = b; }

	void Convert_Vert(Vector3 &vert_out, const Vector2 &vert_in);
	void Convert_Vert(Vector3 &vert_out, float x_in, float y_in);

	void Add_Quad(const RectClass &screen, const RectClass &uv, unsigned long color1, unsigned long color2, unsigned long color3, unsigned long color4);
	void Add_Quad(const RectClass &screen, unsigned long color = 0xFFFFFFFF);
	void Add_Tri(const Vector2 &v0, const Vector2 &v1, const Vector2 &v2, const Vector2 &uv0, const Vector2 &uv1, const Vector2 &uv2, unsigned long color = 0xFFFFFFFF);
	void Add_Line(const Vector2 &a, const Vector2 &b, float width, unsigned long color = 0xFFFFFFFF);
	void Add_Line(const Vector2 &a, const Vector2 &b, float width, unsigned long color, unsigned long color2);
	void Add_Outline(const RectClass &rect, float width = 1.0f, unsigned long color = 0xFFFFFFFF);

	// Depth written into every generated vertex.
	static float ZValue;
	// Converts a packed colour into the vertex buffer's colour format.
	static unsigned long (*ColorConvert)(unsigned long color);

	static void Apply_Stencil_Mask();
	static void End_Stencil_Mask();
	static void Reset_Mask_State();
	static void Set_Mask_Depth_Write_State();
	static void Set_Mask_Depth_Test_State();
	static void Set_Mask_Stencil_Write_State();
	static void Set_Mask_Stencil_Test_State();
	static void Refresh_Stencil_Counter();
	static void Clear_Stencil_Mask();
	static void Disable_Mask();
	static void Begin_Mask_Write();
	static void Begin_Mask_Test();

private:
	Vertex *Allocate_Geometry(unsigned int vertexCount, unsigned int indexCount, unsigned long **indices, unsigned long *baseVertexPair);

	int Shader;
	Vector2 CoordinateScale;
	Vector2 CoordinateOffset;
	VertexArray Vertices;
	Render2DRawArray Indices;
	std::vector<Batch> Batches;
	TextureBaseClass Texture;
	int CurrentBatch;
	bool IsTextured;
};

typedef char Render2DVertexSize[(sizeof(Render2DClass::Vertex) == 0x2C) ? 1 : -1];
typedef char Render2DBatchSize[(sizeof(Render2DClass::Batch) == 0x74) ? 1 : -1];
typedef char Render2DClassSize[(sizeof(Render2DClass) == 0x4C) ? 1 : -1];

#endif
