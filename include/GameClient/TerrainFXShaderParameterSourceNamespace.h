#pragma once
#ifndef BFME2_TERRAINFXSHADERPARAMETERSOURCENAMESPACE_H
#define BFME2_TERRAINFXSHADERPARAMETERSOURCENAMESPACE_H
#include <stddef.h>
#include "assetmanager/AssetFactoryBase.h"
#include "WWLib/RefCountPtr.h"
class TextureClass;
class TerrainFXShaderParameterSourceNamespace {
public:
  virtual void setRenderingMode(int);
  virtual void setBaseTexture(RefCountPtr<TextureClass> texture);
  virtual void setNormalTexture(RefCountPtr<TextureClass> texture);
  virtual void clearTextures(void);
  unsigned char m_namespaceState[20];
  int m_renderingMode;
  AssetFactoryBase *m_baseTextureFactory;
  AssetFactoryBase *m_normalTextureFactory;
};

typedef char TerrainBaseTextureOffset[(offsetof(TerrainFXShaderParameterSourceNamespace, m_baseTextureFactory) == 28) ? 1 : -1];
typedef char TerrainNormalTextureOffset[(offsetof(TerrainFXShaderParameterSourceNamespace, m_normalTextureFactory) == 32) ? 1 : -1];

#endif
