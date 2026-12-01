// Render2DClass: batches screen-space quads and lines into a shared vertex/index buffer.
// Only the members the quad and line builders use are declared so far; the coordinate
// transform maps the range set by Set_Coordinate_Range into the renderer's (-1,1)-(1,-1) space.
#pragma once
#ifndef BFME2_RENDER2DCLASS_H
#define BFME2_RENDER2DCLASS_H

#include "WWMath/Vector2.h"
#include "WWMath/Vector3.h"
#include "WWMath/RectClass.h"

// One 2D vertex as the batch stores it (44 bytes).
struct BfmeRenderVertex
{
	Vector3 Position;
	Vector3 Normal;
	unsigned long Diffuse;
	Vector2 UV;
	Vector2 UV2;
};

typedef char BfmeRenderVertexSizeCheck[(sizeof(BfmeRenderVertex) == 44) ? 1 : -1];

class Render2DClass
{
public:
	void Convert_Vert(Vector3 &vert_out, const Vector2 &vert_in);
	void Convert_Vert(Vector3 &vert_out, float x_in, float y_in);

	void Add_Quad(const RectClass &screen, const RectClass &uv, unsigned long top_left_color, unsigned long top_right_color, unsigned long bottom_left_color, unsigned long bottom_right_color);
	void Add_Quad(const RectClass &screen, unsigned long color);

	// Depth written into every generated vertex.
	static float ZValue;
	// Converts a packed colour into the vertex buffer's colour format.
	static unsigned long (*ColorConvert)(unsigned long color);

private:
	BfmeRenderVertex *allocateGeometry006e(unsigned int vertex_count, unsigned int index_count, unsigned long **indices, unsigned long *base_index);

	int Mode;
	Vector2 CoordinateScale;
	Vector2 CoordinateOffset;
};

#endif
