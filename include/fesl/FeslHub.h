#pragma once
#ifndef BFME2_FESLHUB_H
#define BFME2_FESLHUB_H

class AriesUdp;
class FeslService;
class FeslSession;

class FeslHub
{
public:
	void createTransport();
	FeslSession *getSession() const;
	FeslService *getSecondaryService() const;
	FeslService *getTertiaryService() const;

private:
	char m_header[0x254];
	FeslSession *m_session;
	char m_reserved1[0x14];
	FeslService *m_secondaryService;
	char m_reserved2[0x18];
	FeslService *m_tertiaryService;
	char m_reserved3[0x14];
	AriesUdp *m_transport;
};

#endif
