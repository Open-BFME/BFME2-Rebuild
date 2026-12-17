#pragma once

struct FeslLogContext;
typedef void (*FeslLogOutput)(FeslLogContext* context, const char* text);

// The FESL diagnostic log: formats each message into its own buffer and passes the text to the
// installed output callback.
class FeslLog
{
public:
    virtual void SetOutput(FeslLogContext* context, FeslLogOutput output);
    virtual void Write(const char* text);
    virtual void __cdecl Printf(unsigned int size, const char* format, ...);
    virtual int AssertFailed(const char* expression, const char* file, int line);
    virtual int ErrorFrom(int error, const char* expression, const char* file, int line);
    virtual ~FeslLog();

private:
    FeslLogOutput m_output;
    FeslLogContext* m_context;
    char* m_varArgBuffer;
    unsigned int m_varArgBufferSize;
};

class FeslConnectionState
{
public:
    virtual void Reserved0();
    virtual void Reserved1();
    virtual void SetState(int state, int flags);
};

FeslLog* GetFeslLog();

class FeslConnectionHandler
{
public:
    void onConnectionMade();
    void onConnectionBroken();

private:
    char m_reserved[0x6A4];
    FeslConnectionState* m_connectionState;
};
