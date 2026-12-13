#pragma once
#ifndef BFME2_FESL_ARIESUDP_H
#define BFME2_FESL_ARIESUDP_H

class Rva00661480
{
public:
    int rva00661480(int value);
};

class Obj007F4B80
{
public:
    int m_reserved[2];
    int m_id;
};

class Rva007F4B80
{
public:
    int eq(const Obj007F4B80* other, int first, int second) const;

private:
    int m_reserved[4];
    int m_id;
};

#endif
