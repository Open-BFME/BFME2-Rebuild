// A field accessor of an owner not yet recovered; the pad stands in for the owner.
#pragma once
#ifndef BFME2_RVA0016A490_H
#define BFME2_RVA0016A490_H

struct Rva0016A490Node;

class Rva0016A490
{
public:
	void set(Rva0016A490Node *node);

private:
	Rva0016A490Node *m_node;
};

struct Rva0016A490Node
{
	Rva0016A490 *m_owner0;
	Rva0016A490 *m_owner;
};

#endif
