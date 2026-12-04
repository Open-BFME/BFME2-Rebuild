// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DVegetationBufferBase.h: shared base of W3DTreeBuffer and W3DShrubBuffer.
// Target facts (retail game.dat): constructor 0x000E6AC0 installs vtable
// 0x00BCEAB4 (6 slots: deleting destructor 0x000E6D78, pure loadPostProcess,
// GetSnapshotName 0x000E6B93, base xfer 0x000E63DC, pure slot 4, empty slot 5),
// four vectors at +0x04..+0x33, three resource handles at +0x34..+0x3F, two
// 0x28-byte texture packers at +0x40 and +0x68, 100 sway offsets at +0x90,
// sway state at +0x540..+0x5BB, and m_sinkScale at +0x5BC. SIZE 0x5C0.
#pragma once
#ifndef BFME2_W3DVEGETATIONBUFFERBASE_H
#define BFME2_W3DVEGETATIONBUFFERBASE_H

#include <vector>
#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "WWMath/Vector3.h"

class DX8IndexBufferClass;
class DX8VertexBufferClass;
class RefCountClass;
class TextureClass;
struct BreezeInfo;

class W3DVegetationBufferBase : public Snapshot
{
public:
	enum
	{
		NUM_SWAY_ENTRIES = 100,
		MAX_SWAY_TYPES = 10
	};

	W3DVegetationBufferBase();									// 0x000E6AC0
	virtual ~W3DVegetationBufferBase();							// 0x000E6C6F (deleting 0x000E6D78)

	void rva000E6406(const BreezeInfo &info);					// 0x000E6406
	void rva000E65B1();											// 0x000E65B1

protected:
	virtual const char *GetSnapshotName() const;				// slot 2, 0x000E6B93
	virtual Bool isShadowPass() const = 0;						// slot 4, __purecall
	virtual void doFullUpdate();								// slot 5, 0x000B3FD0

	std::vector<DX8VertexBufferClass *> m_vertexBuffers;		// +0x004
	std::vector<DX8IndexBufferClass *> m_indexBuffers;			// +0x010
	std::vector<Int> m_curNumVertices;							// +0x01C
	std::vector<Int> m_curNumIndices;							// +0x028
	RefCountClass *m_shader;									// +0x034
	TextureClass *m_treeTexture;								// +0x038
	TextureClass *m_shadowTexture;								// +0x03C
	UnsignedByte m_texturePacker[0x28];							// +0x040
	UnsignedByte m_shadowTexturePacker[0x28];					// +0x068
	Vector3 m_swayOffsets[NUM_SWAY_ENTRIES];					// +0x090
	Int m_curSwayVersion;										// +0x540
	Real m_curSwayOffset[MAX_SWAY_TYPES];						// +0x544
	Real m_curSwayStep[MAX_SWAY_TYPES];							// +0x56C
	Real m_curSwayFactor[MAX_SWAY_TYPES];						// +0x594
	Real m_sinkScale;											// +0x5BC
};

typedef char W3DVegetationBufferBaseSize[(sizeof(W3DVegetationBufferBase) == 0x5C0) ? 1 : -1];

#endif
