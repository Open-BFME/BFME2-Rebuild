#pragma once

class BuddyInfo;

struct BuddyListEntry
{
  bool operator<(const BuddyListEntry &other) const;

  BuddyInfo *m_buddy;
  bool m_request;
};

void SwapBuddyListEntries(BuddyListEntry *first, BuddyListEntry *second);
BuddyListEntry *CopyBuddyListEntriesBackward(BuddyListEntry *first, BuddyListEntry *last, BuddyListEntry *destination);

