// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G005C6F9D name-evidence=invented
#include "GameClient/CameraAnimationFrameData.h"
#include "Common/DataChunk.h"

Real Rva00503D8EEvaluate(Real in, Real start, Real end, Real out, Real t);

static const InterpolationTag InterpolationTags[] =
{
	{ 0, 'step' },
	{ 1, 'line' },
	{ 2, 'catm' }
};

// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x005C6F9D size=144 name=?secondarySetCount@RadialMenuLayoutController@@QAEXH@Z evidence=X:proven (wb-assert|wb-file) tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C702D size=61 name=?rva005C702D@Rva005C702D@@QAE_NPAVDataChunkInput@@PAUDataChunkInfo@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool Rva005C702D::rva005C702D(DataChunkInput *file, DataChunkInfo *info)
{
	m_interpolation = 2;
	if (info->m_version >= 2)
	{
		UnsignedInt tag = file->readInt();
		for (UnsignedInt i = 0; i < 3; ++i)
		{
			if (InterpolationTags[i].tag == tag)
			{
				m_interpolation = InterpolationTags[i].interpolation;
				break;
			}
		}
	}
	return true;
}

// FUNCTION: BFME2 0x005C706A size=46 name=?rva005C706A@Rva005C706A@@QAEXPAVDataChunkOutput@@@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
void Rva005C706A::rva005C706A(DataChunkOutput *file)
{
	UnsignedInt tag = 'catm';
	for (UnsignedInt i = 0; i < 3; ++i)
	{
		if (InterpolationTags[i].interpolation == m_interpolation)
		{
			tag = InterpolationTags[i].tag;
			break;
		}
	}
	file->writeInt(tag);
}

// FUNCTION: BFME2 0x005C7098 size=67 name=?doInterpolate@Rva005C7098@@QAEPAVQuaternion@@PAV2@MHHPBV2@H1HHH@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C70DB size=210 name=?doInterpolate@CameraAnimationFrameData@@QAEMMPAMH0H0H0H@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
Real CameraAnimationFrameData::doInterpolate(Real t, Real *prev, Int prevFrame, Real *start, Int startFrame,
	Real *end, Int endFrame, Real *next, Int nextFrame)
{
	switch (m_interpolation)
	{
		case INTERPOLATE_LINEAR:
			return (1.0f - t) * *start + t * *end;

		case INTERPOLATE_SPLINE:
		{
			Real before = (Real)(startFrame - prevFrame);
			Real span = (Real)(endFrame - startFrame);
			Real after = (Real)(nextFrame - endFrame);
			Real in;
			Real out;
			if (before > 0.0f)
				in = (*prev - *start) / before * span + *start;
			else
				in = *prev;
			if (after > 0.0f)
				out = (*next - *end) / after * span + *end;
			else
				out = *next;
			return Rva00503D8EEvaluate(in, *start, *end, out, t);
		}

		default:
			return *start;
	}
}

// FUNCTION: BFME2 0x005C71AD size=654 name=?rva005C71AD@Rva005C71ADView@@QAEPAXPAXM00000000@Z evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C743B size=13 name=?rva005C743B@Rva005C743B@@QBE_NXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
bool Rva005C743B::rva005C743B() const
{
	return m_current >= m_count;
}

// FUNCTION: BFME2 0x005C74B1 size=389 name=?rva005C74B1@Rva005C76C0@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x005C7636 size=138 name=?rva005C7636@Rva005C76C0@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-gap-unit
