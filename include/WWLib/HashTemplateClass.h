// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// HashTemplateClass.h: Zero Hour's hashtemplate.h, the members Init_For_NPatch_Rendering and its tables need.
#pragma once
#ifndef BFME2_HASHTEMPLATECLASS_H
#define BFME2_HASHTEMPLATECLASS_H

template <class Key>
class HashTemplateKeyClass
{
public:
	static unsigned int Get_Hash_Value(const Key &k);
};

template <class KeyType, class ValueType>
class HashTemplateClass
{
	struct Entry;

public:
	enum
	{
		NIL = -1	// a NULL link
	};

	HashTemplateClass(void);
	~HashTemplateClass(void);

	void Insert(const KeyType &s, const ValueType &d);
	bool Exists(const KeyType &s) const;
	void Remove_All(void);

private:
	HashTemplateClass(const HashTemplateClass &);				// not allowed
	HashTemplateClass &operator=(const HashTemplateClass &);	// not allowed

	static unsigned int Get_Hash_Val(const KeyType &s, const unsigned int hash_array_size);
	void Re_Hash(void);
	int Alloc_Entry(void);

	struct Entry
	{
		int Next;			// next entry of the same hash value, or of the free list
		KeyType Key;
		ValueType Value;
	};

	int *Hash;				// +0x0: the first entry of each hash value
	Entry *Table;			// +0x4: the entries
	int First;				// +0x8: the first free entry
	unsigned int Size;		// +0xC: entries in both arrays, a power of two
};

template <class KeyType, class ValueType>
inline void HashTemplateClass<KeyType, ValueType>::Insert(const KeyType &s, const ValueType &d)
{
	int h = Alloc_Entry();
	unsigned int hval = Get_Hash_Val(s, Size);
	Table[h].Key = s;
	Table[h].Value = d;
	Table[h].Next = Hash[hval];
	Hash[hval] = h;
}

template <class KeyType, class ValueType>
inline void HashTemplateClass<KeyType, ValueType>::Remove_All(void)
{
	for (unsigned int i = 0; i < Size; i++) {
		int f = Hash[i];
		if (f != NIL) {
			int h = f;
			while (Table[h].Next != NIL)
				h = Table[h].Next;
			Table[h].Next = First;	// link to first free
			First = f;				// link to beginning
			Hash[i] = NIL;
		}
	}
}

template <class KeyType, class ValueType>
inline bool HashTemplateClass<KeyType, ValueType>::Exists(const KeyType &s) const
{
	if (Hash) {
		int h = Hash[Get_Hash_Val(s, Size)];
		while (h != NIL) {
			if (Table[h].Key == s)
				return true;
			h = Table[h].Next;
		}
	}
	return false;
}

template <class KeyType, class ValueType>
inline unsigned int HashTemplateClass<KeyType, ValueType>::Get_Hash_Val(const KeyType &s, const unsigned int hash_array_size)
{
	return HashTemplateKeyClass<KeyType>::Get_Hash_Value(s) & (hash_array_size - 1);
}

template <class KeyType, class ValueType>
inline void HashTemplateClass<KeyType, ValueType>::Re_Hash(void)
{
	unsigned int new_size = Size * 2;
	if (new_size < 4)
		new_size = 4;

	Entry *new_table = new Entry[new_size];
	int *new_hash = new int[new_size];

	int cnt = 0;
	int i;

	for (i = 0; i < (int)new_size; i++) {
		new_table[i].Next = NIL;
		new_hash[i] = NIL;
	}

	if (Size) {
		// Existing entries move to their new hash values.
		for (i = 0; i < (int)Size; i++) {
			int h = Hash[i];
			while (h != NIL) {
				unsigned int hVal = Get_Hash_Val(Table[h].Key, new_size);
				new_table[cnt].Key = Table[h].Key;
				new_table[cnt].Value = Table[h].Value;
				new_table[cnt].Next = new_hash[hVal];
				new_hash[hVal] = cnt;
				cnt++;
				h = Table[h].Next;
			}
		}
		delete[] Hash;
		delete[] Table;
	}

	for (i = cnt; i < (int)new_size; i++)
		new_table[i].Next = i + 1;
	new_table[new_size - 1].Next = NIL;

	First = cnt;
	Hash = new_hash;
	Table = new_table;
	Size = new_size;
}

template <class KeyType, class ValueType>
inline int HashTemplateClass<KeyType, ValueType>::Alloc_Entry(void)
{
	if (First == NIL)
		Re_Hash();
	int h = First;
	First = Table[First].Next;
	return h;
}

template <class KeyType, class ValueType>
inline HashTemplateClass<KeyType, ValueType>::HashTemplateClass(void)
	: Hash(0), Table(0), First(NIL), Size(0)
{
}

template <class KeyType, class ValueType>
inline HashTemplateClass<KeyType, ValueType>::~HashTemplateClass(void)
{
	if (Hash)
		delete[] Hash;
	if (Table)
		delete[] Table;
}

#endif
