// BoxAssetFactory.h: the asset factory behind a W3D box.
//
// Target facts: the vftable has 16 slots, AssetFactoryBase's 15 plus Create.
// Slot 0 returns the name's buffer, slot 2 Load reads the box chunk of the
// asset's .w3d file into a new W3dBoxStruct (the first member), slot 6 Unload
// frees it, slot 13 returns 'BOX' and slot 14 sizeof(W3dBoxStruct). Slots 1, 3,
// 5 and 7 share the empty body. The destructor frees the box and the name.
#pragma once
#ifndef BFME2_BOXASSETFACTORY_H
#define BFME2_BOXASSETFACTORY_H

#include "assetmanager/AssetFactoryBase.h"
#include "WW3D2/w3d_file.h"
#include "WWLib/wwstring.h"

class RenderObjClass;

// The factory behind a W3D box: it reads the box chunk of its .w3d file
// on demand and builds an axis-aligned or oriented box render object from it.
// Its type id is 'BOX' and its loaded data is one W3dBoxStruct. The class name
// is a role name; no string spells it.
class BoxAssetFactory : public AssetFactoryBase
{
public:
	virtual const char *GetName(void) { return m_name; }
	virtual void PreLoad(void) {}
	virtual void Load(void);
	virtual void PostLoad(void) {}
	virtual void PreUnload(void) {}
	virtual void Unload(void);
	virtual void PostUnload(void) {}
	virtual ~BoxAssetFactory(void);
	virtual unsigned int GetTypeId(void);
	virtual unsigned int GetMemorySize(void);
	virtual RenderObjClass *Create(void);

protected:
	W3dBoxStruct *m_box;		// the loaded box, NULL until Load
	StringClass m_name;		// the asset name
	int m_filePartFirst;		// passed to GetGameFilePart
	int m_filePartSecond;		// passed to GetGameFilePart
};

#endif
