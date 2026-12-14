#pragma once

// The same message type as FeslMessage below: the ledger records the shared reset under this
// class spelling, and the request stubs that call it use that spelling.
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

// A FESL transaction message: the game writes a request into it or reads a reply from it. Only the
// leading fields are declared; the message is always used through a pointer. The setters encode
// one key into the message text and record a failed encode as error -100.
class FeslMessage
{
public:
	void Clear();
	void SetString(const char *key, const char *value);
	void SetRaw(const char *key, const char *value);
	void SetInt(const char *key, int value);
	void SetInt64(const char *key, __int64 value);
	void SetFlag(const char *key, unsigned char value);
	bool GetString(const char *key, char *destination, int size);

	char m_header[28];
	int m_kind; // +1C four-character request code
};

// One entry of a FESL service's transaction table: the service code and the transaction's name.
struct FeslTransaction
{
	const char *m_service;
	const char *m_name;
	int m_unknown08;
};
