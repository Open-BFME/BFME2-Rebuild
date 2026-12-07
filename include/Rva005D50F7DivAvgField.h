#pragma once

struct StringRecordSlot
{
	char m_data[20];
};

class Rva005D50F7DivAvgField
{
public:
	int get() const;

private:
	StringRecordSlot *m_begin;
	StringRecordSlot *m_end;
};
