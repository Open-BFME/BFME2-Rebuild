// LivingWorldAnimObject.h: a named model on the living world map, read from a LivingWorldAnimObject INI block.
#pragma once
#ifndef BFME2_LIVINGWORLDANIMOBJECT_H
#define BFME2_LIVINGWORLDANIMOBJECT_H

#include "Common/AsciiString.h"
#include "Common/Coord3D.h"
#include "Common/GameType.h"
#include "Common/Snapshot.h"

class LivingWorldVisual;

class LivingWorldAnimObject : public Snapshot
{
public:
	LivingWorldAnimObject(const AsciiString &name);
	virtual ~LivingWorldAnimObject();

	const AsciiString &getName() const { return m_name; }
	void rva003FD690(const Coord3D *position);	// moves the object and its visual
	void rva003FD6E0();	// deletes the visual
	Bool rva003FD849();	// creates the visual

protected:
	virtual void loadPostProcess() {}	// Snapshot slot 1: retail's function returns at once
	virtual const char *GetSnapshotName() const;
	virtual void xfer(Xfer *xfer);

private:
	LivingWorldVisual *m_visual;	// +0x04
	// m_frame to m_shadow and m_position are named after their INI keywords.
	Real m_frame;	// +0x08
	AsciiString m_model;	// +0x0C
	Bool m_hasAnim;	// +0x10
	Bool m_xfer;	// +0x11 saved with the game
	Real m_orientAngle;	// +0x14
	UnsignedShort m_shadow;	// +0x18
	AsciiString m_name;	// +0x1C
	Coord3D m_position;	// +0x20
};
typedef char LivingWorldAnimObjectSize[(sizeof(LivingWorldAnimObject) == 0x2C) ? 1 : -1];

#endif
