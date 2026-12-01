#pragma once
#ifndef BFME2_FESL_TRANSACTOR_H
#define BFME2_FESL_TRANSACTOR_H

class FeslConnectionListener
{
public:
	virtual void destroy();
	virtual void notify(int code);
	virtual void setState(int state, int detail);
};

class FeslConnectionHandler
{
public:
	void onConnectionMade();
	void onConnectionBroken();

private:
	char m_reserved[0x6a4];
	FeslConnectionListener *m_listener;
};

class Rva00665A30
{
public:
	int increment();

private:
	int m_reserved[3];
	int m_count;
};

#endif
