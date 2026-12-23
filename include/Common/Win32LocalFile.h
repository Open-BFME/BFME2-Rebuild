// Win32LocalFile.h: the file Win32LocalFileSystem opens. It uses LocalFile's operations and has its own virtual table.
#pragma once
#ifndef BFME2_WIN32LOCALFILE_H
#define BFME2_WIN32LOCALFILE_H

#include "Common/LocalFile.h"

class Win32LocalFile : public LocalFile
{
public:
	Win32LocalFile();
};

#endif
