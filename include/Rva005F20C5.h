#pragma once

struct Rva005F20C5Node
{
    unsigned char color;
    Rva005F20C5Node *parent;
    Rva005F20C5Node *left;
    Rva005F20C5Node *right;
};

class Rva005F20C5
{
public:
    void erase(Rva005F20C5Node *node);
    void rva005F20F2();

private:
    Rva005F20C5Node *m_head;
    unsigned int m_size;
};
