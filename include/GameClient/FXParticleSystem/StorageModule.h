// FXParticleSystem/StorageModule.h: the particle storage modules, which keep the
// live particles of one particle system.
#pragma once
#ifndef BFME2_FXPARTICLESYSTEM_STORAGEMODULE_H
#define BFME2_FXPARTICLESYSTEM_STORAGEMODULE_H

#include "Common/Xfer.h"

// A particle linked into a storage module's list (next/previous links and
// the in-list flag are the only members this unit touches).
struct Rva003AFD22Node {
	char m_particleData[0x64];
	Rva003AFD22Node *m_next;
	Rva003AFD22Node *m_prev;
	char m_reserved[0x8];
	bool m_inList;
};

// The base particle storage: an intrusive doubly linked list of particles.
class ParticleSystemStorageModule {
public:
	virtual ~ParticleSystemStorageModule();
	void rva003AFD22(Rva003AFD22Node *node);
	void rva003AFD5C(Rva003AFD22Node *node);

protected:
	int m_reserved[3];
	UnsignedInt m_count;
	Rva003AFD22Node *m_head;
	Rva003AFD22Node *m_tail;
};

class CPUParticleSystemStorageModule : public ParticleSystemStorageModule {
public:
	virtual void xfer(Xfer *xfer);
};

// The GPU storage keeps two cursors into a particle array.
class Rva003B03F3 {
public:
	bool rva003B03F3();

private:
	char m_reserved[0x34];
	int m_begin;
	int m_end;
};

#endif // BFME2_FXPARTICLESYSTEM_STORAGEMODULE_H
