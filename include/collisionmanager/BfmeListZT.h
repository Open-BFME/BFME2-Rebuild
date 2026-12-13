// BfmeListZT.h: the collision library's node pool list (ledger names ?bfmeFreeZT@BfmeListZT@@).
// Nodes hang on a doubly linked chain; a freed node goes to the front of the spare chain.
#pragma once
#ifndef BFME2_BFMELISTZT_H
#define BFME2_BFMELISTZT_H

struct BfmeLinkXX;

struct BfmeNodeZT
{
	BfmeLinkXX *m_first;
	BfmeLinkXX *m_second;
	unsigned int m_firstID;
	unsigned int m_secondID;
	char m_contactState[28];
	BfmeNodeZT **m_prevLink;	// the slot that points at this node
	BfmeNodeZT *m_next;
};

class BfmeListZT
{
public:
	void bfmeFreeZT(BfmeNodeZT *node);

private:
	char m_unused0[0xADEC];
	BfmeNodeZT *m_spare;
	BfmeNodeZT *m_unused1;
	BfmeNodeZT *m_at;
};

class CollisionContactTable
{
public:
	void releaseNode(BfmeNodeZT *node);
	void remove(BfmeNodeZT *entry);

private:
	BfmeNodeZT *m_buckets[1171];
	BfmeNodeZT *m_spare;
	unsigned int m_index;
	BfmeNodeZT *m_at;
};

#endif
