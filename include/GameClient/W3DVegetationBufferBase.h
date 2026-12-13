// W3DVegetationBufferBase.h: the base of the tree and shrub draw buffers.
// The constructor builds four vectors after the table pointer, two texture records, the 100
// sway offsets, sets the sway version to -1 and copies a global frame count into the sink
// scale; the derived buffers' own members start right after it. The table holds the
// destructor, a pure slot, GetSnapshotName ("W3DVegetationBufferBase"), xfer (version 1
// unless light CRC), a second pure slot and an empty body. W3DTreeBuffer's vertex loader
// locks the first vector's entries as vertex buffers and the third's as index buffers, bounds
// each buffer by the counts in the second and fourth, and iterates the first's size.
#pragma once
#ifndef BFME2_W3DVEGETATIONBUFFERBASE_H
#define BFME2_W3DVEGETATIONBUFFERBASE_H

#include <vector>
#include "Common/GameType.h"
#include "Common/Snapshot.h"
#include "WWMath/Vector3.h"

class DX8IndexBufferClass;
class DX8VertexBufferClass;
class Xfer;

class Rva000E6B93Named
{
public:
	const char *name() const;
};

class W3DVegetationBufferBase : public Snapshot
{
public:
	W3DVegetationBufferBase();
	virtual ~W3DVegetationBufferBase();

	void rva000E65B1();

protected:
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

	enum { NUM_SWAY_ENTRIES = 100, MAX_SWAY_TYPES = 10 };

	std::vector<DX8VertexBufferClass *> m_vertexTree;	// +0x04
	std::vector<Int> m_curNumTreeVertices;			// +0x10
	std::vector<DX8IndexBufferClass *> m_indexTree;		// +0x1C
	std::vector<Int> m_curNumTreeIndices;			// +0x28
	UnsignedByte m_unk0x34[0x90 - 0x34];
	Vector3 m_swayOffsets[NUM_SWAY_ENTRIES];		// +0x90
	Int m_curSwayVersion;					// +0x540
	Real m_curSwayOffset[MAX_SWAY_TYPES];			// +0x544
	Real m_curSwayStep[MAX_SWAY_TYPES];			// +0x56C
	Real m_curSwayFactor[MAX_SWAY_TYPES];			// +0x594
	Real m_sinkScale;					// +0x5BC
};

#endif
