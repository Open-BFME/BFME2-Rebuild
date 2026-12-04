// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DTreeBuffer.h: batched draw buffer for trees in a scene.
// Target facts (retail game.dat): constructor 0x000EDE35 builds
// W3DVegetationBufferBase (+0x000, size 0x5C0), installs vtable 0x00BCEEA4
// (6 slots: deleting destructor 0x000EDF07, loadPostProcess 0x000EAF80,
// GetSnapshotName 0x000EDB39, xfer 0x000ED47D, slot 4 returning false
// 0x0047A699, slot 5 setting m_anythingChanged 0x000EDB3F), constructs
// 1200 TTree records of stride 0xE8 at +0x5C0, count/flags and cull-camera
// vector at +0x44540..+0x44557, 64 TTreeType records of stride 0x5C at
// +0x44558, and trailing count/state at +0x45C58..+0x45C67. SIZE 0x45C68.
#pragma once
#ifndef BFME2_W3DTREEBUFFER_H
#define BFME2_W3DTREEBUFFER_H

#include <vector>
#include "Common/AsciiString.h"
#include "Common/Coord2D.h"
#include "Common/Coord3D.h"
#include "Common/GameType.h"
#include "GameClient/W3DVegetationBufferBase.h"
#include "WWMath/Matrix3D.h"
#include "WWMath/SphereClass.h"
#include "WWMath/Vector3.h"

class CameraClass;
class MeshClass;
class RenderObjClass;
class W3DTreeDrawModuleData;
class Xfer;

enum W3DToppleState
{
	TOPPLE_UPRIGHT = 0,
	TOPPLE_FALLING = 1,
	TOPPLE_FOGGED = 2,
	TOPPLE_DOWN = 3
};

struct Rva000EAFA4Coord3
{
	Real x;
	Real y;
	Real z;
};

struct Rva000EAFA4Coord2 : public Coord2D
{
};

struct TTree
{
	Vector3 location;						// +0x00
	Real scale;								// +0x0C
	Matrix3D transform;						// +0x10
	Int treeType;							// +0x40
	Bool visible;							// +0x44
	SphereClass bounds;						// +0x48
	Int drawableID;							// +0x58
	Int pushAside;							// +0x5C
	Int swayType;							// +0x60
	Int firstIndex;							// +0x64
	Int bufferNdx;							// +0x68
	Real m_angularVelocity;					// +0x6C
	Real m_angularAcceleration;				// +0x70
	Coord3D m_toppleDirection;				// +0x74
	Int m_toppleState;						// +0x80
	Real m_angularAccumulation;				// +0x84
	Bool m_unk88;							// +0x88
	UnsignedInt m_options;					// +0x8C
	Matrix3D m_mtx;							// +0x90
	UnsignedInt m_sinkFramesLeft;			// +0xC0
	Bool m_sinking;							// +0xC4
	Int m_morphState;						// +0xC8
	Int m_origTreeType;						// +0xCC
	Int m_morphTreeType;					// +0xD0
	UnsignedInt m_morphFramesLeft;			// +0xD4
	RenderObjClass *m_morphFromObj;			// +0xD8
	RenderObjClass *m_morphToObj;			// +0xDC
	Int m_curAlpha;							// +0xE0
	Int m_targetAlpha;						// +0xE4
};

struct TTreeType
{
	MeshClass *m_mesh;						// +0x00
	Vector3 m_offset;						// +0x04
	SphereClass m_bounds;					// +0x10
	const W3DTreeDrawModuleData *m_data;	// +0x20
	Coord2D m_texOrigin[2];					// +0x24
	Coord2D m_texSize[2];					// +0x34
	Bool m_doShadow;						// +0x44
	AsciiString m_shadowTextureName;		// +0x48
	AsciiString m_modelName;				// +0x4C
	AsciiString m_textureName;				// +0x50
	AsciiString m_templateName;				// +0x54
	Int m_morphTreeType;					// +0x58
};

class W3DTreeBuffer : public W3DVegetationBufferBase
{
public:
	W3DTreeBuffer();						// 0x000EDE35
	virtual ~W3DTreeBuffer();				// 0x000EDA94 (deleting 0x000EDF07)

	void rva000EA21A(Bool visible);			// 0x000EA21A
	void rva000EA24D();						// 0x000EA24D
	void rva000EA2C0(void *drawableID);		// 0x000EA2C0
	bool rva000EA48D(void *drawableID, const Coord3D *direction, float speed);			// 0x000EA48D
	bool rva000EA644(void *drawableID);		// 0x000EA644
	bool rva000EA6A7(void *drawableID);		// 0x000EA6A7
	Bool rva000EAFA4(Int treeIndex, Rva000EAFA4Coord3 *outPos, Real *outRadius,
		Rva000EAFA4Coord2 *outTexOrigin, Rva000EAFA4Coord2 *outTexSize);				// 0x000EAFA4
	void rva000EB08C(Int treeIndex, Bool fade);	// 0x000EB08C
	void rva000EB0E6(Int treeIndex);		// 0x000EB0E6
	Bool rva000EB2AC(Int drawableID, Bool fade);	// 0x000EB2AC
	void rva000EB2EF(Int treeIndex);		// 0x000EB2EF
	void startMorph(Int treeIndex, Int morphMode);	// 0x000ECA4D
	Bool rva000ECF2A(UnsignedInt drawableID, Int morphMode);	// 0x000ECF2A

protected:
	virtual void xfer(Xfer *xfer);			// slot 3, 0x000ED47D

	void updateTopplingTree(TTree *tree);	// 0x000EA746
	void updateTexture();					// 0x000EB40F

private:
	enum { MAX_TREES = 1200, MAX_TYPES = 64 };

	TTree m_trees[MAX_TREES];				// +0x005C0
	Int m_numTrees;							// +0x44540
	Bool m_anythingChanged;					// +0x44544
	Bool m_anyPushChanged;					// +0x44545
	Bool m_doCull;							// +0x44546
	std::vector<CameraClass *> m_cullCameras;	// +0x44548
	Bool m_initialized;						// +0x44554
	Bool m_isTerrainPass;					// +0x44555
	Bool m_needToUpdateTexture;				// +0x44556
	TTreeType m_treeTypes[MAX_TYPES];		// +0x44558
	Int m_numTreeTypes;						// +0x45C58
	Bool m_anyTreeSettled;					// +0x45C5C
	Int m_treeStep;							// +0x45C60
	Bool m_alphaChanged;					// +0x45C64
};

typedef char TTreeSize[(sizeof(TTree) == 0xE8) ? 1 : -1];
typedef char TTreeTypeSize[(sizeof(TTreeType) == 0x5C) ? 1 : -1];
typedef char W3DTreeBufferSize[(sizeof(W3DTreeBuffer) == 0x45C68) ? 1 : -1];

#endif
