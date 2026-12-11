#pragma once

class Rva00661B00LeaField { public: void *get() const; char m_pad[0x31]; mutable char m_field; };
class Rva00661B70DwordField { public: int get() const; char m_pad[0x108]; int m_value; };
class Rva00661B80DwordField { public: int get() const; char m_pad[0x10C]; int m_value; };
class Rva00661C40LeaGetter { public: void *get() const; char m_pad[0x94]; mutable char m_field; };
class Rva00661C50LeaGetter { public: void *get() const; char m_pad[0x90]; mutable char m_field; };
class Rva00661C60LeaGetter { public: void *get() const; char m_pad[0x190]; mutable char m_field; };
class Rva00661C80LeaGetter { public: void *get() const; char m_pad[0x1E0]; mutable char m_field; };
class Rva00661D30ByteField { public: unsigned char get() const; char m_pad[0x14]; unsigned char m_value; };
class Rva00661E60DwordField { public: int get() const; char m_pad[0x64]; int m_value; };
class Rva00661E70LeaField { public: void *get() const; char m_pad[0x6C]; mutable char m_field; };
class Rva00661FD0DwordField { public: int get() const; char m_pad[0x40]; int m_value; };

class BfmeI1052
{
public:
    unsigned char m_reserved[16];
};

struct BfmeRecord00800C80
{
    int m_transactionId;
    unsigned char m_reserved[12];
    BfmeI1052 m_address;
};

class BfmeH1052
{
public:
    void bfmeDo1052(int reply, BfmeI1052* address, int transactionId);
    void forward00800C80(BfmeRecord00800C80* record);
};

class FeslProbeToken;

class BfmeSlotFB
{
public:
    FeslProbeToken* m_key;
    unsigned char m_reserved[32];
};

class Gen_00800880
{
public:
    BfmeSlotFB* bfmeFind(void* key);

private:
    unsigned char m_reserved[212];
    BfmeSlotFB m_slots[8];
};
