#pragma once

#include "DirtySock/protomangle.h"

class BfmeE1036
{
public:
    void bfmeGo1036E();

private:
    unsigned char m_interfaces[8];
    ProtoMangleRefT *m_mangle;
    int m_state;
    unsigned char m_resultPrefix[8];
    unsigned int m_peerAddress;
    int m_peerPort;
    int m_startTime;
};
