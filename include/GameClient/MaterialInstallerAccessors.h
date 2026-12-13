// Placeholder layouts for small accessor rows in src/unk/O00094C58.cpp.
#pragma once
#include "Common/AsciiString.h"

class Rva00094DA8 {
public:
	bool rva00094DA8();

private:
	char m_pad[0xC0];
	int m_state;
};

struct Rva00094DB3Vector {
	Rva00094DB3Vector(float ix, float iy, float iz) : x(ix), y(iy), z(iz) {}

	float x;
	float y;
	float z;
};

class Rva00094DB3 {
public:
	Rva00094DB3Vector rva00094DB3() const;

private:
	char m_pad[0x6C];
	float m_x;
	float m_y;
	float m_z;
};

struct Rva00094DD3Val {
	float value;
	int extra;
};

class Rva00094DD3 {
public:
	void rva00094DD3(Rva00094DD3Val *out);

private:
	char m_pad[0x50];
	float m_value;
	int m_extra;
};

class Rva00095224AsciiField {
public:
	AsciiString get() const;

private:
	char m_pad[0xAC];
	AsciiString m_name;
};

class Rva0009533CFloatField {
public:
	float get() const;

private:
	char m_pad[0xD0];
	float m_value;
};


struct Rva00SlotFloat3Copy {
	Rva00SlotFloat3Copy(const Rva00SlotFloat3Copy &other) : value(other.value), first(other.first), second(other.second) {}

	float value;
	int first;
	int second;
};

class Rva00095343 {
public:
	Rva00SlotFloat3Copy rva00095343();

private:
	char m_pad[0xD4];
	Rva00SlotFloat3Copy m_slot;
};

class MaterialInstallerState {
public:
	bool isActive() const;

private:
	char m_pad0[0x20];
	bool m_enabled;
	char m_pad1[0x97];
	int m_state;
};
