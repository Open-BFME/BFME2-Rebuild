#pragma once

class AsciiString;
class Rva003F9FA9;
class Xfer;
struct FieldParse;

// Observed prefix of the living-world manager, including its primary subsystem interface.
#pragma pack(push,1)
class LivingWorldManager
{
public:
	virtual ~LivingWorldManager();
	virtual void init();
	virtual bool loadIniFilesFromLegend();
	virtual void postProcessLoad();
	virtual bool attemptReload(bool *needsRestart);
	virtual bool attemptRefresh();
	virtual const FieldParse *getFieldParse() const;
	virtual void postReload(bool needsRestart);
	virtual void clearReloadState();
	virtual void reset();
	virtual void update();
	virtual bool dumpToCSV(const char *fileName);
	virtual void draw();
	virtual void updatePhase(int phase);

	Rva003F9FA9 *rva00214060(const AsciiString &name);
	void rva0021427A();

	unsigned char m_unknown04[0x10];
	unsigned char m_mapInfo[0xDC];
	float m_spawnArmyMoveSpeed;
	unsigned char m_mapInfoTail[0xD0];
	bool m_mapInfoLoaded;
};
#pragma pack(pop)
