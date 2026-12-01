#pragma once

class File;

class BfmeB996Range
{
public:
    char checkRange(int *tag, unsigned int *length, char *error);

private:
    int m_unknown0;
    File *m_file; // offset 4
    int m_unknown8;
    unsigned int m_end; // offset 12
};
