#pragma once

typedef char *(*GenAllocateFunction)(unsigned int size, int flags);
typedef void (*GenReleaseFunction)(char *block, int flags);

// The FESL allocator: forwards each request to the allocation or release callback installed in it.
class GenAlloc
{
public:
    virtual void setAllocate(GenAllocateFunction allocate);
    virtual void setRelease(GenReleaseFunction release);
    virtual char *allocate(unsigned int size, int flags); // null when no allocation callback is installed
    virtual void release(char *block, int flags);         // ignores a null block
    virtual int reserved4();                             // both remaining slots return zero
    virtual int reserved5();

private:
    GenAllocateFunction m_allocate;
    GenReleaseFunction m_release;
};

GenAlloc *Gen007EFFC0();
