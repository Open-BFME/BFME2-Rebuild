// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// W3DTreeBuffer.h: the tree draw buffer.
// The constructor runs W3DVegetationBufferBase's, builds 1200 tree records of 0xE8 bytes and
// 64 tree types of 0x5C bytes through the EH vector iterators, sets the tree-index step to 1
// and clears the flags around them. Its table overrides the base's slot 1 (sets the texture,
// vertex and refresh flags), slot 2 (GetSnapshotName "W3DTreeBuffer"), slot 3 (xfer, version 4)
// and slots 4 and 5 (a folded `return false` and a setter of the change flag).
// Zero Hour's TTree replaces the sine and cosine of the angle with a rotation matrix and adds
// the morph, fade and sink state after the topple state.
#pragma once

#include "Common/AsciiString.h"
#include "Common/Coord2D.h"
#include "Common/Coord3D.h"
#include "Common/GameType.h"
#include "GameClient/W3DVegetationBufferBase.h"
#include "WWMath/Matrix3D.h"
#include "WWMath/SphereClass.h"
#include "WWMath/Vector3.h"

class MeshClass;
class RenderObjClass;
class W3DTreeDrawModuleData;
class Xfer;

enum W3DToppleState
{
	TOPPLE_UPRIGHT = 0,
	TOPPLE_FALLING,
	TOPPLE_FOGGED,
	TOPPLE_DOWN
};

struct TTree
{
	Vector3 location;				// +0x00
	Real scale;					// +0x0C
	Matrix3D transform;				// +0x10 orientation passed to addTree
	Int treeType;					// +0x40
	Bool visible;					// +0x44
	SphereClass bounds;				// +0x48
	Int drawableID;					// +0x58 a DrawableID; xfer passes it to XferDrawableID(Xfer *, int *)
	Int pushAside;					// +0x5C
	Int swayType;					// +0x60
	Int firstIndex;					// +0x64
	Int bufferNdx;					// +0x68
	Real m_angularVelocity;				// +0x6C
	Real m_angularAcceleration;			// +0x70
	Coord3D m_toppleDirection;			// +0x74
	W3DToppleState m_toppleState;			// +0x80
	Real m_angularAccumulation;			// +0x84
	Bool m_unk0x88;					// +0x88
	UnsignedInt m_options;				// +0x8C
	Matrix3D m_mtx;					// +0x90
	UnsignedInt m_sinkFramesLeft;			// +0xC0
	Bool m_sinking;					// +0xC4
	Int m_morphState;				// +0xC8
	Int m_originalTreeType;				// +0xCC
	Int m_morphTreeType;				// +0xD0
	UnsignedInt m_morphFramesLeft;			// +0xD4
	RenderObjClass *m_morphFromRobj;		// +0xD8
	RenderObjClass *m_morphToRobj;			// +0xDC
	Int m_alpha;					// +0xE0
	Int m_targetAlpha;				// +0xE4
};

struct TTreeType
{
	MeshClass *m_mesh;				// +0x00
	Vector3 m_offset;				// +0x04
	SphereClass m_bounds;				// +0x10
	const W3DTreeDrawModuleData *m_data;		// +0x20
	Coord2D m_uvScale[2];				// +0x24
	Coord2D m_uvOffset[2];				// +0x34
	Bool m_doShadow;				// +0x44
	AsciiString m_shadowTextureName;		// +0x48
	AsciiString m_modelName;			// +0x4C
	AsciiString m_textureName;			// +0x50
	AsciiString m_templateName;			// +0x54
	Int m_morphTreeType;				// +0x58
};

class W3DTreeBuffer : public W3DVegetationBufferBase
{
public:
	W3DTreeBuffer();
	virtual ~W3DTreeBuffer();

	void rva000EA21A(Bool visible);
	void rva000EA24D();
	void rva000EA2C0(DrawableID drawableID);
	Bool updateTreePosition(DrawableID drawableID, Vector3 position, const Matrix3D *transform);
	bool rva000EA48D(DrawableID drawableID, const Coord3D *direction, float speed);
	bool rva000EA644(DrawableID drawableID);
	bool rva000EA6A7(DrawableID drawableID);
	Bool rva000EAFA4(Int treeIndex, Coord3D *outPos, Real *outRadius, Coord2D *outUVScale, Coord2D *outUVOffset);
	void rva000EB08C(Int treeIndex, Bool fade);
	void rva000EB0E6(Int treeIndex);
	Bool rva000EB2AC(DrawableID drawableID, Bool fade);
	void rva000EB2EF(Int treeIndex);
	void updateMorphs();
	Int addTreeType(const AsciiString &modelName, const AsciiString &textureName,
		const W3DTreeDrawModuleData *data, Int shadowType,
		const AsciiString &shadowTextureName, const AsciiString &templateName);
	void startMorph(Int treeIndex, Int morphMode);
	Int addMorphTreeType(const AsciiString &morphTemplateName, Int shadowType,
		const AsciiString &shadowTextureName);
	void addTree(DrawableID id, Coord3D location, Real scale, const Matrix3D *transform,
		Real randomScaleAmount, const W3DTreeDrawModuleData *data, Int shadowType,
		const AsciiString &shadowTextureName, const AsciiString &templateName);
	void enable();
	Bool rva000ECF2A(DrawableID drawableID, Int morphMode);

protected:
	virtual void loadPostProcess();
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

	void updateTexture();
	void updateTopplingTree(TTree *tree);

	enum { MAX_TREE_VERTEX = 30000, MAX_TREE_INDEX = 60000, MAX_TREES = 1200, MAX_TYPES = 64 };

	TTree m_trees[MAX_TREES];			// +0x5C0
	Int m_numTrees;					// +0x44540
	Bool m_anythingChanged;				// +0x44544
	Bool m_updateAllKeys;				// +0x44545
	Bool m_needToCull;				// +0x44546
	UnsignedByte m_unk0x44547[0x44554 - 0x44547];
	Bool m_initialized;				// +0x44554
	Bool m_isTerrainPass;				// +0x44555
	Bool m_needToUpdateTexture;			// +0x44556
	TTreeType m_treeTypes[MAX_TYPES];		// +0x44558
	Int m_numTreeTypes;				// +0x45C58
	Bool m_unk0x45C5C;				// +0x45C5C set when the buffers are reloaded or a tree lands
	Int m_treeIndexStep;				// +0x45C60
	Bool m_needToRefreshVertices;			// +0x45C64
};
