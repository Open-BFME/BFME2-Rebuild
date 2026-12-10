#pragma once

#include "Common/AsciiString.h"

class AptMovieClipFrame
{
public:
	AptMovieClipFrame(int movieLevel, const AsciiString &frameName);
	virtual ~AptMovieClipFrame();
	void DeleteContentMovieClip();
	bool CreateContentMovieClip(const AsciiString &content, const AsciiString &name,
		int *movieLevel, AsciiString *contentName);

private:
	int m_movieLevel;
	AsciiString m_frameName;
	bool m_contentCreated;
};
