// Asset factory registered for a named hierarchy prototype. Only the layout
// and constructor are needed by the registration helper.
#pragma once
#ifndef BFME2_HIERARCHYPROTOTYPEFACTORY_H
#define BFME2_HIERARCHYPROTOTYPEFACTORY_H

#include "assetmanager/AssetFactoryBase.h"

class HierarchyPrototypeFactory : public AssetFactoryBase
{
public:
	HierarchyPrototypeFactory(const char *name, int a, int b);
	virtual ~HierarchyPrototypeFactory(void);
	virtual const char *GetName(void);
	virtual void PreLoad(void);
	virtual void Load(void);
	virtual void PostLoad(void);
	virtual void PreUnload(void);
	virtual void Unload(void);
	virtual void PostUnload(void);
	virtual unsigned int GetTypeId(void);
	virtual unsigned int GetMemorySize(void);

private:
	int m_unk14;
	int m_unk18;
	int m_a;
	int m_b;
};

#endif
