// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DSmudge.h: the Direct3D renderer of the heat-smudge sets.
#pragma once
#ifndef BFME2_W3DSMUDGE_H
#define BFME2_W3DSMUDGE_H

#include "GameClient/Smudge.h"

class DX8IndexBufferClass;
class RenderInfoClass;
class SmudgeGroupClass;
template <class T> class ShareBufferClass;

class W3DSmudgeManager : public SmudgeManager
{
public:
	W3DSmudgeManager();
	virtual ~W3DSmudgeManager();

	virtual void init(void);
	virtual void reset(void);
	virtual void ReleaseResources(void);
	virtual void ReAcquireResources(void);

	void render(RenderInfoClass &rinfo);
	bool testHardwareSupport(void);		// does the video card support the effect

private:
	SmudgeGroupClass *m_smudgeGroup;
	ShareBufferClass<Vector3> *m_posBuffer;
	ShareBufferClass<unsigned int> *m_RGBABuffer;
	ShareBufferClass<float> *m_sizeBuffer;
	DX8IndexBufferClass *m_indexBuffer;
	Int m_backBufferWidth;
	Int m_backBufferHeight;
	UnsignedInt m_smudgeColor;
};

typedef char W3DSmudgeManagerSize[(sizeof(W3DSmudgeManager) == 0x44) ? 1 : -1];

#endif
