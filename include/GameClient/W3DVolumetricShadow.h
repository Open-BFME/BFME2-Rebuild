#pragma once
#include <stddef.h>
#include "WWMath/AABoxClass.h"
#include "WW3D2/Shadow.h"
class RenderObjClass;
class W3DShadowGeometry;
struct PolyNeighbor;
#pragma pack(push,1) // DRAFT layout policy; all known offsets asserted below
class W3DVolumetricShadow : public Shadow {
public:
  int bfmeIntersectsVisibleBounds(const AABoxClass &box) const;
protected:
  void addSilhouetteEdge(int meshIndex, PolyNeighbor *visible, PolyNeighbor *hidden);
public:
  void addNeighborlessEdges(int meshIndex, PolyNeighbor *us);
protected:
  void addSilhouetteIndices(int meshIndex, short edgeStart, short edgeEnd);
public:
  W3DVolumetricShadow *m_next;
  W3DShadowGeometry *m_geometry;
  char m_unknownRenderState[4];
  RenderObjClass *m_robj; // 0x74
  char m_unknown_0x78[0x08];
  float m_robjExtent; // 0x80
};
#pragma pack(pop)

typedef char W3DVolumetricShadowGeometryOffset[(offsetof(W3DVolumetricShadow, m_geometry) == 108) ? 1 : -1];
