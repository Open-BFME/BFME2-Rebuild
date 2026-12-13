// BfmeThingZU.h: a thing linked into two lists at once (partitionmanager_impl.cpp).
// Each link records the list it is on and the thing behind it. Only the words
// bfmeUnhookZU touches are described: the first list at +8 with its back thing
// at +0xC, the second list at +0x18 with its back thing at +0x1C.
#pragma once

class BfmeThingZU;

// The head of one of the lists: its first word points at the first thing.
struct BfmeListZU
{
	BfmeThingZU *First;
};

class BfmeThingZU
{
public:
	void bfmeUnhookZU();

private:
	char m_unknown00[8];
	BfmeListZU *m_firstOn;
	BfmeThingZU *m_firstBack;
	char m_unknown10[8];
	BfmeListZU *m_secondOn;
	BfmeThingZU *m_secondBack;
};
