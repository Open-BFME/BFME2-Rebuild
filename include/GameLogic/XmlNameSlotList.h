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

protected:
	char *m_cursor;
	char *m_start;
	char *m_lineStart;
	int m_line;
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

	XmlNameSlotList(char *text, char *buffer, int bufferSize);

	char *skipWhitespace(char *p);
	bool parseEntity(char *out);
	bool skipComment();
	int scanText();
	void restoreSavedChar();
	void setBuffer(char *buffer, int bufferSize);
	const char *tagAt(int index);
	const char *nameAt(int index);

private:
	// One named character entity such as lt or amp.
	struct Entity
	{
		const char *name;
		char value;
	};

	enum
	{
		MAX_SLOTS = 4,
	};

	static Entity s_entities[5];

	bool m_closing;
	char *m_buffer;
	int m_bufferSize;
	char *m_text;
	char *m_patchPos;
	char m_patchChar;
	int m_slotCount;
	Slot m_slots[MAX_SLOTS];
};

#endif // BFME2_XMLNAMESLOTLIST_H
