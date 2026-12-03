// A singly linked list of nodes keyed by an integer, each holding a vector of Object pointers.
#pragma once
#ifndef BFME2_KEYEDVECTORNODE_H
#define BFME2_KEYEDVECTORNODE_H

#include "Common/Vector.h"

class Object;

class KeyedVectorNode
{
public:
	explicit KeyedVectorNode(int key);
	~KeyedVectorNode();

	_STL::vector<Object *> m_values;	// +0x00
	int m_key;							// +0x0C
	KeyedVectorNode *m_next;			// +0x10
};

class KeyedVectorNodeList
{
public:
	int eraseByKey(int key);

	KeyedVectorNode *m_cursor;			// +0x00
	KeyedVectorNode *m_head;			// +0x04
};

#endif
