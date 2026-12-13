// XmlNameSlotList.h: the small in-place XML lexer the Lua script engine uses
// to walk script event files, and the element record it fills with
// tag/name slots.
#pragma once
#ifndef BFME2_XMLNAMESLOTLIST_H
#define BFME2_XMLNAMESLOTLIST_H

// Cursor state over a NUL-terminated text buffer.
class BfmeLexEAN
{
public:
	int bfmeFailEAN(int result);
	int bfmeScanEAN();
	bool scanEntity(char *character);

	struct Entity
	{
		const char *name;
		char character;
	};

protected:
	char *m_cursor;
	int m_depth;
	char *m_lineStart;
	int m_line;
	bool m_closing;
	char *m_buffer;
	int m_bufferCapacity;
	char *m_text;
};

class XmlNameSlotList : public BfmeLexEAN
{
public:
	// One attribute slot: a tag and its value text.
	struct Slot
	{
		char tag[33];
		char name[64];
	};

	const char *getTail();					// the text of the current tag
	int count();							// the number of slots read from the current element
	int finish();							// reads on to the end of the element: 0 at the end of the file, 1 for a nested element, 2 when it closed
	const char *tagAt(int index);
	const char *nameAt(int index);
	char *rva005423F0(char *text);
	int scanElement();
	bool skipComment();
	void rva005427F1();

private:
	char *m_patchPos;
	char m_patchChar;
	int m_slotCount;
	Slot m_slots[4];
};

#endif // BFME2_XMLNAMESLOTLIST_H
