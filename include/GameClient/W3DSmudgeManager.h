// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#pragma once

#include "GameClient/Smudge.h"
#include "WWMath/Vector4.h"

class DX8IndexBufferClass;
class RenderInfoClass;
class SmudgeGroupClass;
template <class T> class ShareBufferClass;

// Transformed, lit, textured vertex used by the hardware support probe.
struct SmudgeTestVertex
{
	Vector4 p;
	unsigned long color;
	float u;
	float v;
};

class W3DSmudgeManager : public SmudgeManager
{
public:
	W3DSmudgeManager();
	virtual ~W3DSmudgeManager();
	virtual void init();
	virtual void reset();
	virtual void ReleaseResources();
	virtual void ReAcquireResources();

	bool testHardwareSupport();
	void render(RenderInfoClass &rinfo);

private:
	SmudgeGroupClass *m_smudgeGroup;
	ShareBufferClass<Vector3> *m_posBuffer;
	ShareBufferClass<unsigned int> *m_RGBABuffer;
	ShareBufferClass<float> *m_sizeBuffer;
	DX8IndexBufferClass *m_indexBuffer;
	int m_backBufferWidth;
	int m_backBufferHeight;
	unsigned int m_smudgeColor;
};

typedef char W3DSmudgeManagerSize[(sizeof(W3DSmudgeManager) == 0x44) ? 1 : -1];
