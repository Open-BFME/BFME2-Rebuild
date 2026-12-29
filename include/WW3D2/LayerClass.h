// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// LayerClass.h: a scene, the camera that views it and the clear that precedes it, linked into a list of layers.
// Target facts: WW3D::Render(const LayerListClass &) 0x00118760 starts at the tail sentinel's previous link (+0x18) and walks
// the previous links (+8) while the node is valid; WW3D::Render(const LayerClass &) 0x00118700 reads the clear flags
// +0xC and +0xD, the clear color +0x10, the scene +0x1C and the camera +0x20. It tests the camera for null before the
// setup, but the scene overload 0x00118660 it then calls uses the camera without a test.
#pragma once
#ifndef BFME2_LAYER_H
#define BFME2_LAYER_H

#include "WWLib/listnode.h"
#include "WWMath/Vector3.h"

class SceneClass;
class CameraClass;

class LayerClass : public Node<LayerClass *>
{
public:
	bool Clear;					// +0x0C
	bool ClearZ;				// +0x0D
	Vector3 ClearColor;			// +0x10
	SceneClass *Scene;			// +0x1C
	CameraClass *Camera;		// +0x20
};

typedef char LayerClassSize[(sizeof(LayerClass) == 0x24) ? 1 : -1];

// The ledger spells the list as a class of its own (?Render@WW3D@@SA_NABVLayerListClass@@@Z).
class LayerListClass : public List<LayerClass *>
{
};

#endif
