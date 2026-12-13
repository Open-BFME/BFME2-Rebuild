#pragma once

class ServiceHubState
{
public:
	void pump();
	void flush();
	void sendA(int value);
	void sendB();
	void sendC();
	char *getSecret();
	char *getFieldA();
	char *getFieldB();
	char *getFieldC();

	char pad0[0x50];
	char m_fieldA[0x20];
	char m_fieldB[0x10];
	char m_fieldC[0x10];
	char m_tag[0x10];
	char pad1[0x41];
	char m_name[0xa2];
	char m_prefix[0x80];
	char m_secret[0x21];
	int m_limitA;
	int m_limitB;
	int m_limitC;
	unsigned char m_flag;
};

class ServiceHubFacade
{
public:
	virtual void anchor();
	void pump();
	void flush();
	void setLimits(int a, int b, int c);
	void setFlag(unsigned char flag);
	void sendA(int value);
	void sendB();
	void sendC();

private:
	ServiceHubState *m_state;
};
