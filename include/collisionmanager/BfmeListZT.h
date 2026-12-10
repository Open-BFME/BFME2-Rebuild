// BfmeListZT.h: the collision library's node pool list (ledger names ?bfmeFreeZT@BfmeListZT@@).
// Nodes hang on a doubly linked chain; a freed node goes to the front of the spare chain.
#pragma once
#ifndef BFME2_BFMELISTZT_H
#define BFME2_BFMELISTZT_H

struct BfmeNodeZT
{
	char m_unused[0x2C];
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

#endif
