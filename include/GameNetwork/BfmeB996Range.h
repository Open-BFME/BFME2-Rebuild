#pragma once

class File;

class BfmeB996Range
{
public:
    char checkRange(int *tag, unsigned int *length, char *error);

protected:
    int m_unknown0;
    File *m_file; // offset 4
    int m_unknown8;
    unsigned int m_end; // offset 12
};

class BfmeB996 : public BfmeB996Range
{
public:
    char movePair(int *buffer, int *tag, unsigned int *length, unsigned int capacity);
};
