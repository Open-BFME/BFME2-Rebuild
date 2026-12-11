// RenderAsset.h: the factory behind a named render-object prototype.
// Target facts: AssetFactoryBase vftable slots 0, 7, 13, 14 and the added
// slot 15 (Create) are recovered; the prototype pointer sits at +0x54.
#pragma once
#ifndef BFME2_RENDERASSET_H
#define BFME2_RENDERASSET_H

#include "assetmanager/AssetFactoryBase.h"
#include "Common/AsciiString.h"
#include "WW3D2/RenderObjClass.h"
#include "WW3D2/HierarchyAsset.h"

// The factory behind a named render-object prototype. m_prototype is loaded
// on demand and cloned for every request.
class RenderAsset : public AssetHandle
{
public:
	RenderAsset &operator=(const HierarchyPrototypeRef &ref);

	class ModifiedRenderFactory : public AssetFactoryBase
	{
	public:
		virtual const char *GetName(void);
		virtual void PreLoad(void) {}
		virtual void Load(void) {}
		virtual void PostLoad(void) {}
		virtual void PreUnload(void) {}
		virtual void Unload(void) {}
		virtual void PostUnload(void);
		virtual unsigned int GetTypeId(void);
		virtual unsigned int GetMemorySize(void);
		virtual RenderObjClass *Create(void);

		AsciiString m_name;				// +0x14
		unsigned char m_unrecovered[0x3C];	// +0x18..+0x53
		RenderObjClass *m_prototype;		// +0x54
	};
};

typedef char RenderAssetFactorySize[(sizeof(RenderAsset::ModifiedRenderFactory) == 0x58) ? 1 : -1];

#endif
