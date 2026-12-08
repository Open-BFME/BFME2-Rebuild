// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=G004020CE name-evidence=invented
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// Portions derived from Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
#include "Common/GlobalData.h"
#include "Common/MessageStream.h"
#include "Common/Player.h"
#include "Common/PlayerList.h"
#include "Common/Radar.h"
#include "GameClient/CommandButton.h"
#include "GameClient/CommandXlat.h"
#include "GameClient/DrawableList.h"
#include "GameClient/GameClient.h"
#include "GameClient/GameWindow.h"
#include "GameClient/InGameUI.h"
#include "GameClient/Mouse.h"
#include "GameClient/View.h"

// Window messages GameWindow.h does not name yet (Zero Hour's names).
enum { GWM_NONE = 0, GWM_MOUSE_ENTERING = 17, GWM_MOUSE_LEAVING = 18, GWM_MOUSE_POS = 24 };

// Indices into TheGuiCommandNames, and the NEED_TARGET_POS bit of TheCommandOptionNames.
enum
{
	GUI_COMMAND_ATTACK_MOVE = 10,
	GUI_COMMAND_SPECIAL_POWER = 24,
	GUI_COMMAND_SPECIAL_POWER_FROM_COMMAND_CENTER = 32,
	GUI_COMMAND_SPELL_BOOK = 38
};
enum { NEED_TARGET_POS = 1 << 5 };

// FUNCTION: BFME2 0x004020CE size=903 name=?LeftHUDInput@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// Input procedure for the left HUD, the radar window.
WindowMsgHandledType LeftHUDInput(GameWindow *window, UnsignedInt msg, UnsignedInt mData1, UnsignedInt mData2)
{
	Player *player = ThePlayerList->getLocalPlayer();

	// Without a usable radar, just eat input over the radar window.
	if (!TheRadar->isRadarForced() && (TheRadar->isRadarHidden() || !player->hasRadar()))
		return MSG_HANDLED;

	switch (msg)
	{
		case GWM_NONE:
		case GWM_MOUSE_ENTERING:
		case GWM_MOUSE_LEAVING:
		{
			// Keep the cursor of a power that can be fired through the radar.
			const CommandButton *command = TheInGameUI->getGUICommand();
			if (!(command && (command->getOptions() & NEED_TARGET_POS)
				&& (command->getCommandType() == GUI_COMMAND_SPECIAL_POWER
					|| command->getCommandType() == GUI_COMMAND_SPECIAL_POWER_FROM_COMMAND_CENTER
					|| command->getCommandType() == GUI_COMMAND_SPELL_BOOK)))
			{
				const DrawableList *drawableList = TheInGameUI->getAllSelectedLocalDrawables();
				Mouse::MouseCursor cur = Mouse::ARROW;

				if (!(drawableList->empty() || msg == GWM_MOUSE_LEAVING))
				{
					if (command && command->getCommandType() == GUI_COMMAND_ATTACK_MOVE)
						cur = Mouse::ATTACKMOVETO;
					else
						cur = Mouse::MOVETO;
				}

				TheMouse->setCursor(cur);
			}
			return MSG_HANDLED;
		}

		case GWM_MOUSE_POS:
		{
			ICoord2D mouse;
			mouse.x = mData1 & 0xFFFF;
			mouse.y = mData1 >> 16;

			ICoord2D screenPos;
			window->winGetScreenPosition(&screenPos.x, &screenPos.y);

			// Make the mouse position relative to this window.
			mouse.x -= screenPos.x;
			mouse.y -= screenPos.y;

			ICoord2D radar;
			if ((!TheRadar->isRadarHidden() || TheRadar->isRadarForced())
				&& TheRadar->localPixelToRadar(&mouse, &radar))
			{
				const CommandButton *command = TheInGameUI->getGUICommand();
				if (command && (command->getOptions() & NEED_TARGET_POS)
					&& (command->getCommandType() == GUI_COMMAND_SPECIAL_POWER
						|| command->getCommandType() == GUI_COMMAND_SPECIAL_POWER_FROM_COMMAND_CENTER
						|| command->getCommandType() == GUI_COMMAND_SPELL_BOOK))
				{
					Int index = TheMouse->getCursorIndex(command->getCursorName());
					if (index != Mouse::INVALID_MOUSE_CURSOR)
						TheMouse->setCursor((Mouse::MouseCursor)index);
					else
						TheMouse->setCursor(Mouse::CROSS);
				}
				else
				{
					// Hotkeys can change the command while the mouse stays inside the radar,
					// so entering and leaving are not enough to keep the move cursor current.
					const DrawableList *drawableList = TheInGameUI->getAllSelectedLocalDrawables();
					Mouse::MouseCursor cur = Mouse::ARROW;

					if (!(drawableList->empty() || msg == GWM_MOUSE_LEAVING))
					{
						if (command && command->getCommandType() == GUI_COMMAND_ATTACK_MOVE)
							cur = Mouse::ATTACKMOVETO;
						else
							cur = Mouse::MOVETO;
					}

					TheMouse->setCursor(cur);
				}
			}
			break;
		}

		// Eaten, so the world under the radar does not react to them.
		case GWM_LEFT_UP:
		case GWM_MIDDLE_DOWN:
		case GWM_MIDDLE_UP:
		case GWM_RIGHT_UP:
			break;

		case GWM_RIGHT_DOWN:
		case GWM_LEFT_DOWN:
		{
			ICoord2D mouse;
			ICoord2D radar;
			ICoord2D size;
			ICoord2D screenPos;
			Coord3D world;

			window->winGetSize(&size.x, &size.y);

			mouse.x = mData1 & 0xFFFF;
			mouse.y = mData1 >> 16;

			window->winGetScreenPosition(&screenPos.x, &screenPos.y);

			// Make the mouse position relative to this window.
			mouse.x -= screenPos.x;
			mouse.y -= screenPos.y;

			if ((!TheRadar->isRadarHidden() || TheRadar->isRadarForced())
				&& TheRadar->localPixelToRadar(&mouse, &radar)
				&& TheRadar->radarToWorld(&radar, &world))
			{
				// With nothing selected, or on the look button, move the view.
				const DrawableList *drawableList = TheInGameUI->getAllSelectedLocalDrawables();
				if (drawableList->empty()
					|| msg == (TheWritableGlobalData->m_alternateMouseSetup ? GWM_LEFT_DOWN : GWM_RIGHT_DOWN))
				{
					TheTacticalView->lookAt(&world);
					break;
				}

				const CommandButton *command = TheInGameUI->getGUICommand();
				if (command && (command->getOptions() & NEED_TARGET_POS)
					&& (command->getCommandType() == GUI_COMMAND_SPECIAL_POWER
						|| command->getCommandType() == GUI_COMMAND_SPECIAL_POWER_FROM_COMMAND_CENTER
						|| command->getCommandType() == GUI_COMMAND_SPELL_BOOK))
				{
					TheGameClient->evaluateContextCommand(NULL, &world, CommandTranslator::DO_COMMAND);
				}
				else if (command && command->getCommandType() == GUI_COMMAND_ATTACK_MOVE)
				{
					GameMessage *newMsg = TheMessageStream->appendMessage(GameMessage::MSG_DO_ATTACKMOVETO);
					newMsg->appendLocationArgument(world);

					PickAndPlayInfo info;
					info.m_position = world;
					pickAndPlayUnitVoiceResponse(TheInGameUI->getAllSelectedDrawables(), GameMessage::MSG_DO_ATTACKMOVETO, &info);
					TheInGameUI->setGUICommand(NULL);
				}
				else
				{
					GameMessage *newMsg = TheMessageStream->appendMessage(GameMessage::MSG_DO_MOVETO);
					newMsg->appendLocationArgument(world);

					PickAndPlayInfo info;
					info.m_position = world;
					pickAndPlayUnitVoiceResponse(drawableList, GameMessage::MSG_DO_MOVETO, &info);
				}
			}
			break;
		}

		default:
			return MSG_IGNORED;
	}

	return MSG_HANDLED;
}

// FUNCTION: BFME2 0x00402455 size=1291 name=?ControlBarSystem@@YA?AW4WindowMsgHandledType@@PAVGameWindow@@III@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00402960 size=299 name=?HideControlBar@@YAX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00402A8B size=102 name=?ShowControlBar@@YAX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00402AF1 size=40 name=?ToggleControlBar@@YAX_N@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
// FUNCTION: BFME2 0x00402B19 size=202 name=?parseLivingWorldBuildingIconDefinition@@YAXPAVINI@@@Z evidence=N:ledger tier=B hypothesis:mm1-gap-unit
