// Rva001805E0: the particle emitter asset factory. It owns a particle emitter
// definition and hands out emitters built from it.
// Target facts:
// - Constructor (name, two ints): AssetFactoryBase's constructor, the
//   definition pointer at +0x14 cleared, a StringClass name at +0x18
//   (StringClass(const char *, bool)), the two ints at +0x1C and +0x20.
//   The registering function allocates 0x24 bytes.
// - 16 slots: the 15 AssetFactoryBase slots, GetTypeId returning 'PART', and
//   a 16th slot that loads the factory and returns a new emitter built from
//   the definition (ParticleEmitterClass::Create_From_Definition).
#pragma once
#ifndef BFME2_RVA001805E0_H
#define BFME2_RVA001805E0_H

#include "assetmanager/AssetFactoryBase.h"
#include "WWLib/wwstring.h"

class ParticleEmitterClass;
class ParticleEmitterDefClass;

class Rva001805E0 : public AssetFactoryBase
{
public:
	Rva001805E0(const char *name, int arg1, int arg2);
	virtual ~Rva001805E0(void);						// 9

	virtual const char *GetName(void);					// 0
	virtual void PreLoad(void) {}						// 1
	virtual void Load(void) {}						// 2
	virtual void PostLoad(void) {}						// 3
	virtual void PreUnload(void) {}						// 5
	virtual void Unload(void);						// 6
	virtual void PostUnload(void) {}					// 7
	virtual unsigned int GetTypeId(void);					// 13
	virtual unsigned int GetMemorySize(void);				// 14
	virtual ParticleEmitterClass *rva00180587(void);			// 15

	ParticleEmitterDefClass *m_definition;	// +0x14
	StringClass m_name;			// +0x18
	int m_arg1;				// +0x1C
	int m_arg2;				// +0x20
};

#endif
