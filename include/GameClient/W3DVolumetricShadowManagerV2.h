// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DVolumetricShadowManagerV2: the volumetric shadow manager. Its members are the shared dynamic vertex and index buffers, the head of the
// shadow list, the two open write locks and the vertex and index counts the locks cover.
#pragma once
#ifndef BFME2_W3DVOLUMETRICSHADOWMANAGERV2_H
#define BFME2_W3DVOLUMETRICSHADOWMANAGERV2_H

#include <stddef.h>
#include "Common/GameType.h"
#include "WW3D2/IndexBufferClass.h"
#include "WW3D2/Shadow.h"
#include "WW3D2/VertexBufferClass.h"

// A volumetric shadow as the manager's list sees it: the Shadow base, one unrecovered word, then the link.
class W3DVolumetricShadowListNode : public Shadow
{
public:
	Int m_unk0x68;
	W3DVolumetricShadowListNode *m_next;
};

class W3DVolumetricShadowManagerV2
{
public:
	Bool ReAcquireResources();
	void InitDeviceForShadowPass(Int invert);
	void lockBuffers();
	void removeShadow(W3DVolumetricShadowListNode *shadow);
	void removeAllShadows();
	void hideAll();
	void showAll();

	DX8VertexBufferClass *m_vertexBuffer;
	DX8IndexBufferClass *m_indexBuffer;
	W3DVolumetricShadowListNode *m_shadowList;
	VertexBufferClass::WriteLockClass *m_vertexLock;
	IndexBufferClass::WriteLockClass *m_indexLock;
	Int m_vertexCount;
	Int m_indexCount;
};
typedef char W3DVolumetricShadowListNodeNextOffset[(offsetof(W3DVolumetricShadowListNode, m_next) == 0x6C) ? 1 : -1];
typedef char W3DVolumetricShadowManagerV2ListOffset[(offsetof(W3DVolumetricShadowManagerV2, m_shadowList) == 0x08) ? 1 : -1];
typedef char W3DVolumetricShadowManagerV2IndexCountOffset[(offsetof(W3DVolumetricShadowManagerV2, m_indexCount) == 0x18) ? 1 : -1];

#endif
