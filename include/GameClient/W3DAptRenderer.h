#pragma once

#include <d3d9.h>
#include "WWMath/Matrix4.h"
#include "WW3D2/TextureAsset.h"

class DX8VertexBufferClass;
struct VertexFormatXYZDUV2;

// The constructor initializes the texture handle and three matrices, followed
// by the dynamic vertex buffer and its used, pending, and end cursors.
class W3DAptRenderer
{
public:
    LPVOID __fastcall BeginTriangleList(int triangles);
    void rva00110CFE();

private:
    bool m_stateDirty;
    bool m_textureDirty;
    TextureAsset m_texture;
    int m_mode;
    unsigned m_stencilReference;
    Matrix4x4 m_world;
    Matrix4x4 m_savedView;
    Matrix4x4 m_savedProjection;
    DX8VertexBufferClass *m_vertexBuffer;
    int m_usedVertices;
    int m_pendingVertices;
    VertexFormatXYZDUV2 *m_vertexEnd;
};
