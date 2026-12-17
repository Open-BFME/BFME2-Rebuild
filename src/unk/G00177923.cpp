// cl: /O1
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G00177923 name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x00177923 size=287 name=?Rva00177923Init@@YAXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00177A42 size=137 name=?set@Rva0090F8C0Holder@@QAEXHPAVRefCountClass@@000@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00177ACB size=432 name=?rva00177ACBPackColor@@YAXPAIPBVRva00177ACBColor4@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00177C7B size=45 name=?copyVec3Strided@@YAXPAURva0090FB60Vec3@@HPBU1@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00177CA8 size=467 name=?rva00177CA8ConvertColors@@YAXPAIHPBVRva00177ACBColor4@@H@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00177E7B size=26 name=?Rva0090F270StridedFill@@YAXPADHHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00177E95 size=50 name=?rva00177E95@@YAXPAMHMMMH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00177EC7 size=70 name=?rva00177EC7@@YAXPAURva00177EC7Pair@@AAU1@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00177F0D size=39 name=?copyPairsStrided@@YAXPAXHPBURva0090FE10Pair@@H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00177F34 size=78 name=_Rva00177F34 evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00177F82 size=3781 name=?Render@Rva00177860@@QAEXAAVRenderInfoClass@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit

#include "WW3D2/IndexBufferClass.h"
#include "WWMath/Vector2.h"
#include "WWMath/Vector3.h"
#include "WWMath/StridedCursor.h"

enum {
	MAX_QUADS = 512,
	QUAD_INDEX_COUNT = MAX_QUADS * 6
};

static IndexBufferClass *QuadIndexBuffer;
static IndexBufferClass *SortingQuadIndexBuffer;

void Init_Quad_Index_Buffers()
{
	if (!QuadIndexBuffer) {
		QuadIndexBuffer = new DX8IndexBufferClass(QUAD_INDEX_COUNT);
		SortingQuadIndexBuffer = new SortingIndexBufferClass(QUAD_INDEX_COUNT);

		{
			IndexBufferClass::WriteLockClass lock(QuadIndexBuffer, 0);
			unsigned short *indices = lock.Get_Index_Array();
			int vertex = 1;
			for (int i = 0; i < MAX_QUADS; ++i) {
				indices[0] = vertex - 1;
				indices[1] = vertex;
				indices[2] = vertex + 1;
				indices[3] = vertex;
				indices[4] = vertex + 2;
				indices[5] = vertex + 1;
				indices += 6;
				vertex += 4;
			}
		}
		{
			IndexBufferClass::WriteLockClass lock(SortingQuadIndexBuffer, 0);
			unsigned short *indices = lock.Get_Index_Array();
			int vertex = 1;
			for (int i = 0; i < MAX_QUADS; ++i) {
				indices[0] = vertex - 1;
				indices[1] = vertex;
				indices[2] = vertex + 1;
				indices[3] = vertex;
				indices[4] = vertex + 2;
				indices[5] = vertex + 1;
				indices += 6;
				vertex += 4;
			}
		}
	}
}

void copyVec3Strided(StridedCursor out, int dstStride, const Vector3 *src, int count)
{
	while (count--) {
		*out.vec3 = *src++;
		out.bytes += dstStride;
	}
}

void StridedFill(StridedCursor out, int stride, int value, int count)
{
	while (count--) {
		*out.word = value;
		out.bytes += stride;
	}
}

void FillVec3Strided(StridedCursor out, int stride, float x, float y, float z, int count)
{
	while (count--) {
		out.real[0] = x;
		out.real[1] = y;
		out.real[2] = z;
		out.bytes += stride;
	}
}

void FlipV(Vector2 *out, Vector2 &uv)
{
	out->X = uv.X;
	out->Y = uv.Y;
	if (uv.X != 0.0f) {
		uv.X = 0.0f;
		uv.Y = 1.0f - uv.Y;
	} else {
		uv.X = 1.0f;
	}
}

void copyPairsStrided(StridedCursor out, int dstStride, const Vector2 *src, int count)
{
	while (count--) {
		*out.pair = *src++;
		out.bytes += dstStride;
	}
}
