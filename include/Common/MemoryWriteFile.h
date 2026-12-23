// MemoryWriteFile.h: a File that writes into a heap block it grows as
// needed. The constructor starts empty with the cursor at the beginning,
// marks the file open for writing and names it from its argument, falling
// back to this class's own name when no argument is supplied. The
// destructor frees the heap block, releases the trailing string member
// and then runs the File destructor.
// Virtual table, slot by slot in File's order: the deleting destructor
// (slot 0) runs the real destructor and then frees the object when
// asked; open (slot 1) refuses and reports failure; close (slot 2) is
// inherited from File; read (slot 3) reports failure; write (slot 4) is
// this class's growing write, declared below; seek (slot 5) is the
// in-memory seek shared with MemoryReadFile, positioning the cursor
// within the stored extent and refusing to move past it; nextLine
// (slot 6) does nothing; scanInt, scanReal and scanString (slots 7 to 9)
// report failure; print (slot 10) is inherited from File; size (slot 11)
// returns the stored extent; position (slot 12) returns the cursor;
// readEntireAndClose (slot 13) yields nothing; convertToRAMFile
// (slot 14) returns this object; lock and unlock (slots 15 and 16) are
// inherited from File. Only write is declared here, as in the Draft it
// replaces: the other concrete slots are tiny shared bodies that are not
// yet written as members of this class, so they are documented above
// rather than declared.
#pragma once
#include "Common/File.h"

class MemoryWriteFile : public File
{
public:
	virtual int write(const void *buffer, int bytes);	// slot 4: grows the block when needed, copies at the cursor and advances it

protected:
	char *m_data;			// heap block holding the written data
	unsigned int m_size;		// extent of data written so far
	unsigned int m_pos;		// cursor
	unsigned int m_capacity;	// allocated capacity of the block
	AsciiString m_unk0x24;		// trailing string subobject the constructor leaves empty and the destructor releases; no written method observes a use for it, so it keeps an offset placeholder name
};
typedef char MemoryWriteFileSize[sizeof(MemoryWriteFile) == 0x28 ? 1 : -1];
