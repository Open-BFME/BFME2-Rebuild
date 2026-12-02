// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// ProfileFuncLevel.h: the function level profiler's public interface (Zero Hour's profile_funclevel.h). Target facts
// (retail game.dat, the !HAS_PROFILE build): the enumerators and Id getters are empty stubs, and the result writers keep
// an Id, an IdList and a Thread in one dword each.
#pragma once
#ifndef BFME2_PROFILEFUNCLEVEL_H
#define BFME2_PROFILEFUNCLEVEL_H

class ProfileFuncLevel
{
	friend class Profile;
	ProfileFuncLevel(const ProfileFuncLevel &);
	ProfileFuncLevel &operator=(const ProfileFuncLevel &);

public:
	class Id;
	class Thread;

	class IdList
	{
		friend Id;

	public:
		IdList() : m_ptr(0) {}

		bool Enum(unsigned int index, Id &id, unsigned int *countPtr = 0) const;

	private:
		struct Callers *m_ptr;
	};

	class Id
	{
		friend IdList;
		friend Thread;

	public:
		Id() : m_funcPtr(0) {}

		enum
		{
			Total = 0xffffffff
		};

		const char *GetSource() const;
		const char *GetFunction() const;
		unsigned int GetAddress() const;
		unsigned int GetLine() const;
		unsigned __int64 GetCalls(unsigned int frame) const;
		unsigned __int64 GetTime(unsigned int frame) const;
		unsigned __int64 GetFunctionTime(unsigned int frame) const;
		IdList GetCaller(unsigned int frame) const;

	private:
		struct Function *m_funcPtr;
	};

	class Thread
	{
		friend ProfileFuncLevel;

	public:
		Thread() : m_threadID(0) {}

		bool EnumProfile(unsigned int index, Id &id) const;
		unsigned int GetId() const { return m_threadID; }

	private:
		unsigned int m_threadID;
	};

	static bool EnumThreads(unsigned int index, Thread &thread);

private:
	ProfileFuncLevel();
};

#endif
