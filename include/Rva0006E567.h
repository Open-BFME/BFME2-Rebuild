#pragma once

class Rva0006E567Obj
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

class Rva0006E567
{
public:
	void rva0006E567(Rva0006E567Obj *obj, int index);

private:
	unsigned char m_pad[0x150];
	Rva0006E567Obj *m_slots[4];
	int m_count;
};
