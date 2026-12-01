// HTreeAssetFactory.h: the asset factory behind W3D hierarchy (HTree) assets.
//
// Target facts:
// - Register 0x0017FD2F allocates 0x24 bytes for a new factory (constructor
//   0x0017FB41 taking the name and the two file-part ints) unless an asset of
//   that name already exists, and hands it to the asset manager.
// - vftable slots: Load 0x0017FDA7 (slot 2) reads the hierarchy chunk into a
//   new HTreeClass kept at +0x14; GetTypeId 0x0017FB8E (slot 13) returns the
//   four characters 'HIER'; GetMemorySize 0x0017FAFB (slot 14) counts the tree
//   and its pivots.
// - +0x18 is the name, +0x1C and +0x20 the two ints Load passes to
//   GetGameFilePart.
#pragma once
#ifndef BFME2_HTREEASSETFACTORY_H
#define BFME2_HTREEASSETFACTORY_H

#include "assetmanager/AssetFactoryBase.h"

class HTreeClass;

class HTreeAssetFactory : public AssetFactoryBase
{
public:
	HTreeAssetFactory(const char *name, int offset, int size);		// 0x0017FB41

	virtual const char *GetName(void);					// 0
	virtual void PreLoad(void);						// 1
	virtual void Load(void);						// 2: 0x0017FDA7
	virtual void PostLoad(void);						// 3
	virtual void PreUnload(void);						// 5
	virtual void Unload(void);						// 6
	virtual void PostUnload(void);						// 7
	virtual unsigned int GetTypeId(void);					// 13: 0x0017FB8E
	virtual unsigned int GetMemorySize(void);				// 14: 0x0017FAFB

	static void Register(const char *name, int offset, int size);		// 0x0017FD2F

protected:
	HTreeClass *m_tree;			// +0x14
	const char *m_name;			// +0x18
	int m_offset;				// +0x1C
	int m_size;				// +0x20
};

typedef char HTreeAssetFactorySize[(sizeof(HTreeAssetFactory) == 0x24) ? 1 : -1];

#endif
