#pragma once

class InGameHeroSelectInterface
{
public:
	void flashSelectBuilderButton(int frames);

private:
	class Impl
	{
	public:
		struct ButtonState
		{
			unsigned char m_unrecovered[0x18];
			int m_builderFlashFrames;
		};

		unsigned char m_unrecovered[0x10];
		ButtonState *m_buttons;
		unsigned char m_unrecoveredTail[0x1CC];
	};

	Impl *m_impl;
};
