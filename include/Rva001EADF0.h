#pragma once

class Rva001EADF0ByteField
{
public:
	unsigned char get() const;

private:
	char m_pad[0xC2];
	unsigned char m_value;
};

class Rva001EADF7ByteOneSetter
{
public:
	void enable();

private:
	char m_pad[0xC1];
	unsigned char m_value;
};

class Rva001EADFFByteField
{
public:
	unsigned char get() const;

private:
	char m_pad[0xC0];
	unsigned char m_value;
};

class Rva001EAE06ByteField
{
public:
	unsigned char get() const;

private:
	char m_pad[0xC1];
	unsigned char m_value;
};

class Rva001EAE0DByteSlot
{
public:
	void set(unsigned char value);

private:
	char m_pad[0x98];
	unsigned char m_value;
};

class Rva001EAE1AByteField
{
public:
	unsigned char get() const;

private:
	char m_pad[0x98];
	unsigned char m_value;
};

class Rva001EAE21DwordSlot
{
public:
	void set(int value);

private:
	char m_pad[0x90];
	int m_value;
};

class Rva001EAE2E
{
public:
	void rva001EAE2E();
	int rva001EAE36() const;

private:
	char m_pad[0x438];
	unsigned char m_flags;
};

class Rva001EAE43ByteField
{
public:
	unsigned char get() const;

private:
	char m_pad[0x78];
	unsigned char m_value;
};

class Rva001EAE4EFloatField
{
public:
	float get() const;

private:
	char m_pad[0x314];
	float m_value;
};
