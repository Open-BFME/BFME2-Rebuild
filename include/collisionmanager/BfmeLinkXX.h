// BfmeLinkXX.h: intrusive list link used by the collision library (ledger names ?bfmeDropXX@BfmeLinkXX@@).
#pragma once
#ifndef BFME2_BFMELINKXX_H
#define BFME2_BFMELINKXX_H

struct BfmeLinkXX
{
	BfmeLinkXX *m_head;
	int m_unused[3];
	BfmeLinkXX *m_owner;
	BfmeLinkXX *m_next;

	void bfmeDropXX();
};

#endif
