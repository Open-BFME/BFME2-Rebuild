#pragma once
#ifndef BFME2_W3DBUFFBUFFER_H
#define BFME2_W3DBUFFBUFFER_H

#include <set>
#include "Common/AsciiString.h"
#include "Common/GameType.h"

class DX8VertexBufferClass;
class DX8IndexBufferClass;
class Drawable;
class RenderObjClass;
class TBuff;
class W3DBuffDrawModuleData;

// addBuffType registers a render object, model name and pre-draw flag.
// addBuff inserts each new instance into the set for its model.
// The draw loop advances both buffer offsets by the submitted counts.
class W3DBuffBuffer
{
public:
	W3DBuffBuffer();
	~W3DBuffBuffer();

	TBuff *addBuff(Drawable *drawable, const W3DBuffDrawModuleData *data);
	void removeBuff(TBuff *buff);
	void clearAllBuffs();

private:
	enum { MAX_BUFF_TYPES = 10 };
	struct BuffType
	{
		RenderObjClass *model;
		AsciiString modelName;
		Bool preDraw;
	};

	DX8VertexBufferClass *m_vertexBuffer;
	DX8IndexBufferClass *m_indexBuffer;
	Int m_numVertices;
	Int m_numIndices;
	Int m_firstVertex;
	Int m_firstIndex;
	BuffType m_buffTypes[MAX_BUFF_TYPES];
	Int m_numBuffTypes;
	std::set<TBuff *> m_buffs[MAX_BUFF_TYPES];
	Bool m_initialized;
};

typedef char W3DBuffBufferSize[(sizeof(W3DBuffBuffer) == 0x110) ? 1 : -1];

#endif
