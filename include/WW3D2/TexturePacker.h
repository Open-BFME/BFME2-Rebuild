// TexturePacker.h: the texture packer's map of texture handles and the small
// tree operations it uses. Class names built from addresses are the ledger's
// placeholders; member names are role names.
#pragma once
#ifndef BFME2_TEXTUREPACKER_H
#define BFME2_TEXTUREPACKER_H

#include <map>
#include "Common/GameMemory.h"
#include "WWLib/RefCountPtr.h"

class TextureClass;

// Retail calls this release out of line from the tree's erase paths.
template <> RefCountPtr<TextureClass>::~RefCountPtr();

// The texture handle as the packer stores it; its copy constructor is out of line.
class AssetReference : public RefCountPtr<TextureClass>
{
public:
	AssetReference(const AssetReference &that);
};

// Four words kept for each packed texture; their meaning is not recovered.
struct Rva00170999Data
{
	int m_words[4];
};

class Rva00170999
{
public:
	Rva00170999(const AssetReference &asset, const Rva00170999Data &data);
	~Rva00170999();

	AssetReference m_asset;
	Rva00170999Data m_data;
};

class Rva00151DAB
{
public:
	Rva00151DAB(const unsigned int &key, const AssetReference &asset);
	~Rva00151DAB();

	unsigned int m_key;
	AssetReference m_asset;
};

Rva00151DAB Rva00170A3DGet(const unsigned int &key, const AssetReference &asset);
Rva00170999 Rva00170A58Get(const AssetReference &asset, const Rva00170999Data &data);

struct Rva00170AA9Node : public _STL::_Rb_tree_node_base
{
	Rva00170999 m_value;
};

struct Rva00170EFEIter
{
	Rva00170EFEIter(_STL::_Rb_tree_node_base *node) : m_node(node) {}
	Rva00170EFEIter(const Rva00170EFEIter &that) : m_node(that.m_node) {}

	_STL::_Rb_tree_node_base *m_node;
};

class Rva00170A31Iterator
{
public:
	void *previousPayload() const;

	_STL::_Rb_tree_node_base *m_node;
};

// The packer's tree of textures: the head node, whose parent, left and right
// links are the root and the two extremes, and the number of entries.
class Rva00170AA9
{
public:
	void rva00170AA9(Rva00170AA9Node *position);

	_STL::_Rb_tree_node_base *m_header;
	unsigned int m_count;
	_STL::less<unsigned int> m_compare;
};

class Rva00170AE4 : public Rva00170AA9
{
public:
	void rva00170AE4(void *root);
	void rva00170BAD();
};

class Rva00170BFF : public Rva00170AE4
{
public:
	Rva00170EFEIter rva00170EFE(Rva00170EFEIter position, const Rva00170999 &value);
	Rva00170EFEIter rva0017110B(Rva00170EFEIter position, const Rva00170999 &value);
};

class Rva00170B92
{
public:
	void sync();

	unsigned int m_width;
	unsigned int m_height;
	Rva00170BFF m_entries;
	_STL::_Rb_tree_node_base *m_next;
};

class Rva00170EBC
{
public:
	void rva00170EBC(bool flag);

	unsigned int m_width;
	unsigned int m_height;
	Rva00170BFF m_entries;
	_STL::_Rb_tree_node_base *m_next;
	RefCountPtr<TextureClass> m_result;
	bool m_dirty;
	bool m_flag;
};

#endif
