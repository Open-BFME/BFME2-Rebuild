// HierarchyAsset.h: BFME 2's hierarchy (skeleton) asset and its factory.
// Target facts:
// - HierarchyAsset::Register 0x0017FD2F has TextureAsset::Register's shape:
//   unless the name is null or already known (0x0061F0D0), it allocates a
//   0x24-byte factory, runs the constructor 0x0017FB41(name, a, b) and hands
//   it to 0x0061EF90.
// - HierarchyAsset::Factory 0x0017FB41: AssetFactoryBase's constructor, the
//   tree pointer at +0x14 cleared, a StringClass name at +0x18
//   (StringClass(const char *, bool) 0x000F0ED1), the two extra arguments at
//   +0x1C and +0x20. The destructor 0x0017FB94 destroys and frees the tree.
// - Its vftable has GetTypeId 'HIER' 0x0017FB8E and GetMemorySize 0x0017FAFB
//   (the tree and its pivot array) in slots 13 and 14; PostLoad is
//   0x0017FDA7. The meaning of +0x1C and +0x20 is not recovered.
#pragma once
#ifndef BFME2_HIERARCHYASSET_H
#define BFME2_HIERARCHYASSET_H

#include "assetmanager/AssetFactoryBase.h"
#include "WW3D2/NullAsset.h"
#include "WWLib/wwstring.h"

class HTreeClass;
class HTreePrototypeOwner;

class HierarchyAsset
{
public:
	class Factory : public AssetFactoryBase
	{
	public:
		Factory(const char *name, int unk1C, int unk20);		// 0x0017FB41
		virtual ~Factory(void);							// 9: 0x0017FD8B / 0x0017FB94

		virtual const char *GetName(void);
		virtual void PreLoad(void);
		virtual void Load(void) {}						// 2: 0x000B3FD0
		virtual void PostLoad(void);						// 3: 0x0017FDA7
		virtual void PreUnload(void) {}						// 5: 0x000B3FD0
		virtual void Unload(void) {}
		virtual void PostUnload(void);
		virtual unsigned int GetTypeId(void);				// 13: 0x0017FB8E ('HIER')
		virtual unsigned int GetMemorySize(void);				// 14: 0x0017FAFB

		HTreeClass *m_tree;				// +0x14
		StringClass m_name;				// +0x18
		int m_unk1C;					// +0x1C
		int m_unk20;					// +0x20
	};

	static void Register(const char *name, int unk1C, int unk20);		// 0x0017FD2F
	static HTreePrototypeOwner Get(const char *name);			// 0x0017FC1E
};

// A handle to a loaded asset of any kind, as the asset lookups return it.
class HierarchyPrototypeRef : public AssetHandle
{
public:
	AssetFactoryBase *Peek_Factory(void) const { return m_factory; }
};

// The handle that keeps a hierarchy asset's factory alive; it only accepts
// factories whose type id is 'HIER'.
class HTreePrototypeOwner : public AssetHandle
{
public:
	enum { TYPE_ID = 'HIER' };

	HTreePrototypeOwner() {}
	HTreePrototypeOwner(const HierarchyPrototypeRef &ref);
	HTreePrototypeOwner &operator=(const HierarchyPrototypeRef &ref);
};

typedef char HierarchyAssetFactorySize[(sizeof(HierarchyAsset::Factory) == 0x24) ? 1 : -1];

#endif
