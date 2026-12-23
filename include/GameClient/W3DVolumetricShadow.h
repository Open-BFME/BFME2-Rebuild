#pragma once
#include <stddef.h>
#include "WWMath/AABoxClass.h"
#include "WW3D2/Shadow.h"
#include "GameClient/W3DShadowGeometry.h"
class RenderObjClass;
class W3DShadowGeometry;
struct PolyNeighbor;
#pragma pack(push,1) // DRAFT layout policy; all known offsets asserted below
class W3DVolumetricShadow : public Shadow {
public:
  int bfmeIntersectsVisibleBounds(const AABoxClass &box) const;
protected:
  void deleteSilhouette(int meshIndex);
  void addSilhouetteEdge(int meshIndex, PolyNeighbor *visible, PolyNeighbor *hidden);
public:
  void addNeighborlessEdges(int meshIndex, PolyNeighbor *us);
protected:
  void addSilhouetteIndices(int meshIndex, short edgeStart, short edgeEnd);
  void buildSilhouette(int meshIndex, Vector3 *lightPosWorld);
  void resetSilhouette(int meshIndex);
public:
  void rva000EFB68(int lightIndex, int meshIndex, const Vector3 &pos);
  void Update(bool forceUpdate);
  virtual void slot01(); // retail vtable slot 1

  W3DVolumetricShadow *m_next;
  W3DShadowGeometry *m_geometry;
  char m_unknownRenderState[4];
  RenderObjClass *m_robj; // 0x74
  char m_unknown_0x78[0x08];
  float m_robjExtent; // 0x80
  char m_unknownVolumeData[0x1200 - 0x84];
  Vector3 m_lightPosHistory[1][MAX_SHADOW_CASTER_MESHES];
  char m_unk0x1980[0x4180 - 0x1980];
  short *m_silhouetteIndex[MAX_SHADOW_CASTER_MESHES]; // per-mesh silhouette edge indices
  short m_numSilhouetteIndices[MAX_SHADOW_CASTER_MESHES];
  short m_maxSilhouetteEntries[MAX_SHADOW_CASTER_MESHES];
  int m_numIndicesPerMesh[MAX_SHADOW_CASTER_MESHES];
};
#pragma pack(pop)

typedef char W3DVolumetricShadowGeometryOffset[(offsetof(W3DVolumetricShadow, m_geometry) == 108) ? 1 : -1];
typedef char W3DVolumetricShadowSilhouetteIndexOffset[(offsetof(W3DVolumetricShadow, m_silhouetteIndex) == 16768) ? 1 : -1];
typedef char W3DVolumetricShadowSilhouetteOffset[(offsetof(W3DVolumetricShadow, m_numSilhouetteIndices) == 17408) ? 1 : -1];
typedef char W3DVolumetricShadowIndicesOffset[(offsetof(W3DVolumetricShadow, m_numIndicesPerMesh) == 18048) ? 1 : -1];
