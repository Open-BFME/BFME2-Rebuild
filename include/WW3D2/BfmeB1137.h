#pragma once
#include "WW3D2/MaterialPassClass.h"
#include <d3dx9math.h>
#include "WWMath/Vector3.h"
#include "WWMath/Vector4.h"

class BfmeB1137 : public MaterialPassClass
{
public:
    BfmeB1137();
    virtual ~BfmeB1137();
    virtual void Install_Materials() const;
    virtual void UnInstall_Materials() const;

protected:
    mutable float m_propagation;
    mutable float m_growth;
    mutable float m_radius;
    mutable unsigned m_syncTime;
    mutable unsigned m_darkSyncTime;
    mutable float m_scrollX;
    mutable float m_scrollY;
    bool m_enabled;
    mutable TextureAsset m_cloudTexture;
    mutable TextureAsset m_darkCloudTexture;
    mutable TextureAsset m_alphaTexture;
    mutable TextureAsset m_dissipateTexture;
    mutable bool m_installed;
    bool m_cloudsVisible;
    bool m_dissipating;
    mutable Vector3 m_planePoint;
    mutable Vector3 m_planeNormal;
    mutable Vector4 m_plane;
    mutable D3DXMATRIX m_cloudTransform;
    mutable Vector3 m_center;
    mutable float m_worldRadius;
    mutable unsigned m_frame;
};

typedef char BfmeB1137Size[(sizeof(BfmeB1137) == 0xE8) ? 1 : -1];
