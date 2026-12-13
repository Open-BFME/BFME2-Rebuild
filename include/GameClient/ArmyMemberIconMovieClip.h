#pragma once

#include <stddef.h>
#include "Apt/AptRef.h"
#include "GameClient/AptCallbackAdders.h"

class AptMovieClipFrame;
class Image;

namespace StrategicHUD
{
class ArmyMemberIconMovieClip;

// notifyClicked, notifyRollOut and notifyRollOver pass the icon to the
// observer's first, second and third virtual slots through vcall thunks.
class ArmyMemberIconObserver
{
public:
	virtual void onClicked(ArmyMemberIconMovieClip *icon) = 0;
	virtual void onRollOut(ArmyMemberIconMovieClip *icon) = 0;
	virtual void onRollOver(ArmyMemberIconMovieClip *icon) = 0;
};

struct ArmyMemberIconNotifyCall
{
	void (ArmyMemberIconObserver::*notify)(ArmyMemberIconMovieClip *);
	ArmyMemberIconMovieClip *icon;
};

// The 16-byte observer list at +0x08: apply walks the pointers while the
// saved index at +0x0C is latched, so an observer may unregister itself.
struct ArmyMemberIconObserverList
{
	void apply(const ArmyMemberIconNotifyCall &call);
	void forEach(void (ArmyMemberIconObserver::*notify)(ArmyMemberIconMovieClip *), ArmyMemberIconMovieClip *icon);

	ArmyMemberIconObserver **m_items; // +0x00
	ArmyMemberIconObserver **m_end;   // +0x04
	ArmyMemberIconObserver **m_cap;   // +0x08
	UnsignedInt m_index;              // +0x0C
};

// The constructor 0x5FCEA9 allocates its 0x38-byte Impl and installs the
// five-slot table at RVA 0x87A1BC. The destructor restores AptRefTarget's
// table at offset zero after freeing the observer list and Impl.
class ArmyMemberIconMovieClip : public AptRefTarget
{
public:
	class Impl;

	ArmyMemberIconMovieClip(AptMovieClipFrame *frame, const AsciiString &type);
	virtual ~ArmyMemberIconMovieClip();
	virtual void DoUpdate();
	virtual void notifyClicked();
	virtual void notifyRollOut();
	virtual void notifyRollOver();

	int GetMovieLevel() const;
	const AsciiString &GetMovieName() const;

private:
	ArmyMemberIconObserverList m_observers; // +0x08
	Impl *m_impl;                           // +0x18
};

class ArmyMemberIconMovieClip::Impl
{
	friend class ArmyMemberIconMovieClip;

public:
	Impl(ArmyMemberIconMovieClip *owner, AptMovieClipFrame *frame, const AsciiString &type);
	~Impl();

	void Update();
	void SetPortraitImage(const Image *image);
	void SetTypeImage(const Image *image);
	void OnClicked(const char *path);
	void OnInitialized(const char *path);
	void OnRollOver(const char *path);
	void OnTypeRollOut(const char *path);
	void OnTypeRollOver(const char *path);

private:
	ArmyMemberIconMovieClip *m_owner; // +0x00, constructor 0x5FCB47
	AptMovieClipFrame *m_frame;      // +0x04, clip creation call at 0x5FCBBB
	int m_level;                     // +0x08
	AsciiString m_name;              // +0x0C
	AptCommandMapAdder m_commands;   // +0x10, cleanup at 0x5FCAC6
	AptCallbackAdders m_images;      // +0x1C, cleanup at 0x5FCABA
	const Image *m_portrait;         // +0x28, SetPortraitImage
	const Image *m_typeImage;        // +0x2C, SetTypeImage
	int m_quantity;                  // +0x30, quantity update 0x5FC85A
	unsigned char m_flags;           // +0x34, initialization and type rollover
};

typedef char ArmyMemberIconMovieClip_size[(sizeof(ArmyMemberIconMovieClip) == 0x1C) ? 1 : -1];
typedef char ArmyMemberIconMovieClip_Impl_size[(sizeof(ArmyMemberIconMovieClip::Impl) == 0x38) ? 1 : -1];
}
