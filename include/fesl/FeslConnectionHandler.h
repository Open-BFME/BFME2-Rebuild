#pragma once

class FeslLog
{
public:
    virtual void Reserved();
    virtual void Write(const char* text);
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
