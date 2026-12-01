#pragma once
#ifndef BFME2_FESLSESSION_H
#define BFME2_FESLSESSION_H

class FeslChannel;

class FeslSession
{
public:
	FeslChannel *getChannel() const;

private:
	char m_header[0x6a8];
	FeslChannel *m_channel;
};

#endif
