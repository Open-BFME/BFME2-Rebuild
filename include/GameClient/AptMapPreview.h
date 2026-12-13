// AptMapPreview.h: the map preview sub-panel of the multiplayer setup screens (the panel embedded at +0x60 of AptMpGameSetup).
#pragma once
#ifndef BFME2_APTMAPPREVIEW_H
#define BFME2_APTMAPPREVIEW_H

#include <stddef.h>
#include "GameClient/LivingWorldRegionEffectsManager.h"

class AptLivingWorldWindow;
class AsciiString;
class GameInfoTarget;
class GameSlot;
class GameWindow;
class Image;
class LivingWorldRegion;
class MapMetaData;
struct PlayerPosition;

class AptMapPreview
{
public:
	class EmbeddedColorProvider : public RegionColorProvider
	{
	public:
		virtual RGBColor *getRegionColor(RGBColor *out, const LivingWorldRegion *region);

		AptMapPreview *m_owner;
	};

	AptMapPreview(GameInfoTarget *);
	virtual ~AptMapPreview();
	virtual void v04(void *eventData, void *previousRegion);
	virtual void v08();
	virtual void v0C(void *window, void *region, void *flags);

	bool AllowsStartInRegion(int region);
	void GameMapType(int index, char *out, bool skip);
	int rva0057C57B(int button);
	void rva0057C597(bool enable);
	int GetCurrentStrategicScenario();
	void *GetStrategicScenarioComboBoxSelectedCampaign();
	GameSlot *rva0057C688(int startPos);
	int GetMaxNumPlayers();
	const PlayerPosition *GetStartPositionInfoForSlot(int slot);
	void setMode(int mode);
	void bfmeSetMapDescription(MapMetaData *map);
	void UpdateMapTitle(MapMetaData *map);
	void UpdateStrategicScenarioDesc();
	void SelectCampaign(int campaign);
	int GetNextSelectablePlayer(int startPos);
	int getViewerSlot();
	bool IsValidStartPosition(int startPos);
	void rva0057CD66();
	int rva0057CDA1(unsigned int message, unsigned int data1, unsigned int data2);
	void rva0057D10F(MapMetaData *map);
	void rva0057D19A(MapMetaData *map);
	void PopulateStrategicScenario();
	void OnMouseoverRegionChanged_internal(LivingWorldRegion *previous, LivingWorldRegion *current);
	void rva0057D85D(LivingWorldRegion *region);
	MapMetaData *rva0057D922(const AsciiString &mapName);
	void UpdateMapStartSpots(MapMetaData *map);
	void UpdateStrategicStartSpots();
	void rva0057DDAE(MapMetaData *map);
	bool UpdateStartSpots(bool);
	void rva0057E058();
	void rva0057E24B(int game);
	void MapGadgetInit(const char *name, void *data, GameWindow *window);

	EmbeddedColorProvider m_colorProvider;
	unsigned char m_x0C[0x0C];
	GameInfoTarget *m_target;
	int m_mode;
	GameWindow *m_currentMapWindow;
	GameWindow *m_mapPicture;
	GameWindow *m_mapInfo;
	GameWindow *m_descriptionList;
	GameWindow *m_startButtons[8];
	GameWindow *m_scenarioCombo;
	GameWindow *m_scenarioDesc;
	GameWindow *m_territoryDesc;
	const Image *m_picture;
	bool m_flag60;
	bool m_flag61;
	unsigned char m_pad62[2];
	MapMetaData *m_map;
	AptLivingWorldWindow *m_livingWorldWindow;
	int m_x6C;
};
typedef char AptMapPreviewSizeCheck[sizeof(AptMapPreview) == 0x70 ? 1 : -1];

#endif
