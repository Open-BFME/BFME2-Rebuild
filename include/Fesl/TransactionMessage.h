#pragma once

// A lobby transaction message. The retail reset call is recorded under its own
// class spelling, so it is modelled as the base of the message.
class Rva007E8AC0
{
public:
	void run(); // empties the message before a new request is written

	char m_unknown00[0x1C];
	unsigned int m_command; // +1C four-character request code
	char m_unknown20[0x0C];
	int m_state;            // +2C
};

class Rva007E8810Message : public Rva007E8AC0
{
public:
	enum { STATE_REQUEST = 3 };
};
