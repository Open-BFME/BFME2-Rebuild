// MeshAsset.h: BFME 2's mesh asset factory, which loads one MeshClass from a
// part of a game file.
//
// Target facts:
// - Registering a name the asset manager does not know allocates a 0x24-byte
//   factory from that name and the two file-part values and hands it over.
// - The factory holds the loaded MeshClass at +0x14, a StringClass name at
//   +0x18 and the two file-part values at +0x1C and +0x20, which Load passes to
//   GetGameFilePart.
// - Sixteen slots: AssetFactoryBase's fifteen and one more, which loads the
//   asset if needed and returns a clone of the mesh.
// - Slot 13 returns the type id 'MESH'; the owning class name follows
//   MeshAsset::Factory::Load in WorldBuilder's assert strings.
// Register and Create are role names; so are the member names.
#pragma once
#ifndef BFME2_MESHASSET_H
#define BFME2_MESHASSET_H

#include "assetmanager/AssetFactoryBase.h"
#include "WWLib/wwstring.h"

class MeshClass;
class RenderObjClass;

class MeshAsset
{
public:
	class Factory : public AssetFactoryBase
	{
	public:
		Factory(const char *name, int filePartFirst, int filePartSecond);

		virtual const char *GetName(void);					// 0
		virtual void PreLoad(void);						// 1
		virtual void Load(void);						// 2
		virtual void PostLoad(void);						// 3
		virtual void PreUnload(void);						// 5
		virtual void Unload(void);						// 6
		virtual void PostUnload(void);						// 7
		virtual ~Factory(void);							// 9
		virtual unsigned int GetTypeId(void);					// 13
		virtual unsigned int GetMemorySize(void);				// 14
		virtual RenderObjClass *Create(void);					// 15

		MeshClass *m_mesh;				// +0x14
		StringClass m_name;				// +0x18
		int m_filePartFirst;				// +0x1C
		int m_filePartSecond;				// +0x20
	};

	static void Register(const char *name, int filePartFirst, int filePartSecond);
};

typedef char MeshAssetFactorySize[(sizeof(MeshAsset::Factory) == 0x24) ? 1 : -1];

#endif
