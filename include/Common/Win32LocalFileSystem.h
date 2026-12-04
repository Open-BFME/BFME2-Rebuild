// Win32LocalFileSystem.h: the disk file system. Every narrow-path entry point converts to UTF-16 and forwards to the
// wide virtual; vtable slots follow retail declaration order (distinct names keep MSVC from reordering overloads).
#pragma once
#ifndef BFME2_WIN32LOCALFILESYSTEM_H
#define BFME2_WIN32LOCALFILESYSTEM_H

#include "Common/AsciiString.h"
#include "Common/FileInfo.h"

class File;
class FilenameList;

// The disk file system: every narrow-path entry point converts to UTF-16 and forwards to the wide virtual.
class Win32LocalFileSystem
{
public:
	virtual ~Win32LocalFileSystem();
	virtual void slot1();
	virtual File *openFile(const unsigned short *filename, int access, int *extra);
	virtual File *openFileNarrow(const char *filename, int access, int *extra);
	virtual bool doesFileExist(unsigned short *filename);
	virtual bool doesFileExistNarrow(const char *filename);
	virtual void getFileListNarrow(const char *prefix, const char *dir, const char *original, const char *search, FilenameList *list, bool searchSubdirectories);
	virtual void slot7();
	virtual void getFileListAscii(const AsciiString &dir, const AsciiString &original, const AsciiString &search, FilenameList *list, bool searchSubdirectories);
	virtual bool getFileInfo(const unsigned short *filename, FileInfo *info);
	virtual bool getFileInfoNarrow(const char *filename, FileInfo *info);
	virtual bool createDirectory(const unsigned short *directory);
	virtual bool createDirectoryNarrow(const char *directory);
	virtual void slot13();
	virtual void slot14();
	virtual void getFileListInDirectory(unsigned short *prefix, unsigned short *dir, unsigned short *original, unsigned short *search, FilenameList *list, bool searchSubdirectories);
};

#endif
