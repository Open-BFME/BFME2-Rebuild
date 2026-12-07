// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// Win32BIGFileSystem.h: the .big archive file system.
#ifndef BFME2_WIN32BIGFILESYSTEM_H
#define BFME2_WIN32BIGFILESYSTEM_H

#include "Common/ArchiveFileSystem.h"

class Win32BIGFileSystem : public ArchiveFileSystem
{
public:
	virtual void init(bool loadAll);
};

#endif
