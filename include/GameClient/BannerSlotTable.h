// BannerSlotTable.h: remembers the first banner entry seen for each of the two
// banner slots. SIZE 0x8.
// Layout from its entry visitor and free-slot lookup, both of which index the
// two entry pointers at +0x0 by banner slot.
#pragma once
#ifndef BFME2_BANNER_SLOT_TABLE_H
#define BFME2_BANNER_SLOT_TABLE_H

class BannerSlotTable
{
public:
	enum { SLOT_COUNT = 2 };

	// A banner entry; the table only reads the banner slot it was assigned to.
	struct Entry
	{
		unsigned int slot;		// +0x0
	};

	void operator()(Entry &entry);
	unsigned int findFreeSlot() const;

	Entry *m_entries[SLOT_COUNT];	// +0x0
};

#endif // BFME2_BANNER_SLOT_TABLE_H
