// NullAsset.h: the handle to the null render asset and its prototype factory.
// Target facts: the handle is one counted AssetFactoryBase pointer; its
// assignment keeps only factories whose GetTypeId (slot 13) is 'NULL' and the
// prototype factory is a bare 20-byte AssetFactoryBase with its own vftable
// (slot 0 returns the name "NULL", slot 15 builds the render object).
#pragma once
#ifndef BFME2_NULLASSET_H
#define BFME2_NULLASSET_H

#include "assetmanager/AssetFactoryBase.h"

class RenderObjClass;

// A typed asset handle: one counted factory pointer, released on destruction.
class AssetHandle
{
public:
	AssetHandle() : m_factory(0) {}
	~AssetHandle() { if (m_factory) m_factory->ReleaseRef(); }

	// Out-of-line shared bodies: release the factory, or take another handle's.
	void Clear(void);
	AssetHandle &operator=(const AssetHandle &that);

protected:
	AssetFactoryBase *m_factory;
};

// The handle to the null render asset: it only accepts factories whose type
// id is 'NULL' and stays empty for any other asset.
class NullAsset : public AssetHandle
{
public:
	enum { TYPE_ID = 'NULL' };

	// The prototype the asset manager hands out for the null asset.
	class Factory : public AssetFactoryBase
	{
	public:
		Factory() {}
		virtual const char *GetName(void);
		virtual void PreLoad(void);
		virtual void Load(void);
		virtual void PostLoad(void);
		virtual void PreUnload(void);
		virtual void Unload(void);
		virtual void PostUnload(void);
		virtual unsigned int GetTypeId(void);
		virtual unsigned int GetMemorySize(void);
		virtual RenderObjClass *Create(void);
	};

	NullAsset(const AssetHandle &that);

private:
	NullAsset &Assign(const AssetHandle &that);
};

#endif
