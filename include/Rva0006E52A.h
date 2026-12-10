#pragma once

class Rva0006E52AObj
{
public:
	virtual void destroy();

	void addRef() { ++m_refCount; }
	void release()
	{
		if (--m_refCount == 0)
			destroy();
	}

private:
	int m_refCount;
};

class Rva0006E52A
{
public:
	void rva0006E52A(Rva0006E52AObj *obj, int index);

private:
	unsigned char m_pad[0x130];
	Rva0006E52AObj *m_slots[12];
	int m_count;
};
