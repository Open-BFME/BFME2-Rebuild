// AnimationSoundTree.h: the sorted animation-sound table held by
// AnimationSoundClientBehaviorModuleData at +0x8. SIZE 0xC.
// A red-black tree: the header node at +0x0 (allocated from the game heap),
// the node count at +0x4 and the empty key comparator at +0x8.
#pragma once
#ifndef BFME2_ANIMATION_SOUND_TREE_H
#define BFME2_ANIMATION_SOUND_TREE_H

#include <stddef.h>
#include "Common/GameType.h"
#include "Common/GameMemory.h"

struct AnimationSoundTreeNode
{
	char m_color;
	AnimationSoundTreeNode *m_parent;
	AnimationSoundTreeNode *m_left;
	AnimationSoundTreeNode *m_right;
};

// Owns the header node and returns it to the game heap.
struct AnimationSoundTreeHeader
{
	~AnimationSoundTreeHeader()
	{
		if (m_node != NULL)
			freeBlock(m_node);
	}

	AnimationSoundTreeNode *m_node;
};

class AnimationSoundTree
{
public:
	~AnimationSoundTree();
	void rva004CA167(void *subtree);
	void rva004CA26A();

	AnimationSoundTreeHeader m_header;
	UnsignedInt m_nodeCount;
	char m_compare;
};
// SIZE 0xC
typedef char AnimationSoundTree_size[(sizeof(AnimationSoundTree) == 0xC) ? 1 : -1];
typedef char AnimationSoundTree_off_m_nodeCount[(offsetof(AnimationSoundTree, m_nodeCount) == 0x4) ? 1 : -1];

#endif
