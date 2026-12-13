// Portions derived from Command & Conquer Generals and Command & Conquer Generals Zero Hour, (c) Electronic Arts Inc., GPL-3.0-or-later; see LICENSE and NOTICE.
// cl: /D_BFME_RETAIL_TREE_INSERT_LAYOUT /D_STLP_USE_MALLOC /D_STLP_USE_STATIC_LIB /D_STLP_BFME_COPY_TRIVIAL_EXTERN /D_STLP_NO_EXCEPTIONS /EHs /EHc-
// stlport46
// bfmealloc_alloconly

#include <stdlib.h>
#include <stddef.h>
#include <algorithm>
#include "GameNetwork/GameSpy/GSConfig.h"
#include "Common/GameState.h"
#include "GameClient/MapCache.h"

GameSpyConfigInterface *TheGameSpyConfig = 0;

// FUNCTION: BFME2 0x0054E796 size=7 name=?apply@Rva0054E796DwordImmSetter@@QAEXXZ evidence=?:placeholder tier=B hypothesis:mm1-neighbour-callers+shared-data
// FUNCTION: BFME2 0x0054E7EA size=66 name=?getManglerLocation@GameSpyConfig@@UAE_NHAAVAsciiString@@AAG@Z evidence=N:ledger tier=B hypothesis:name:Z
Bool GameSpyConfig::getManglerLocation(Int index, AsciiString &host, UnsignedShort &port)
{
	if (index < 0 || index >= m_manglerHosts.size())
		return false;

	host = m_manglerHosts[index];
	port = m_manglerPorts[index];
	return true;
}

// FUNCTION: BFME2 0x0054E84C size=33 name=?rva0054E84C@Rva0054E84C@@QAE_NXZ evidence=?:placeholder tier=B hypothesis:cohesion
Bool SectionChecker::isInSection()
{
	Bool found = false;
	for (SectionList::iterator it = m_bools.begin(); it != m_bools.end(); ++it)
	{
		found = found || *(*it);
	}
	return found;
}

// FUNCTION: BFME2 0x0054E86D size=47 name=?isPlayerVIP@GameSpyConfig@@UAE_NH@Z evidence=N:ledger tier=B hypothesis:cohesion
Bool GameSpyConfig::isPlayerVIP(Int id)
{
	_STL::set<Int>::const_iterator it = _STL::find(m_vip.begin(), m_vip.end(), id);
	return it != m_vip.end();
}

// FUNCTION: BFME2 0x0054E8CF size=13 name=?pushValue@Rva0054E8CF@@QAEXH@Z evidence=?:placeholder tier=B hypothesis:K
void SectionChecker::addVar(const Bool *var)
{
	m_bools.push_back(var);
}

// FUNCTION: BFME2 0x0054E8DC size=2795 name=??0GameSpyConfig@@QAE@VAsciiString@@@Z evidence=N:ledger tier=B hypothesis:K
GameSpyConfig::GameSpyConfig(AsciiString config) :
	m_natRetryInterval(1000),
	m_natMaxManglerRetries(25),
	m_natManglerRetryInterval(300),
	m_natKeepaliveInterval(15000),
	m_natPortTimeout(10000),
	m_natRoundTimeout(10000),
	m_pingReps(1),
	m_pingTimeout(1000),
	m_pingCutoffGood(300),
	m_pingCutoffBad(600),
	m_restrictGamesToLobby(false),
	m_qmBotID(0),
	m_qmChannel(0)
{
	AsciiString line;
	Bool inPingServers = false;
	Bool inPingDuration = false;
	Bool inQMMaps = false;
	Bool inQMBot = false;
	Bool inManglers = false;
	Bool inVIP = false;
	Bool inNAT = false;
	Bool inCustom = false;

	SectionChecker sections;
	sections.addVar(&inPingServers);
	sections.addVar(&inPingDuration);
	sections.addVar(&inQMMaps);
	sections.addVar(&inQMBot);
	sections.addVar(&inManglers);
	sections.addVar(&inVIP);
	sections.addVar(&inNAT);
	sections.addVar(&inCustom);

	while (config.nextToken(&line, "\n"))
	{
		if (line.getCharAt(line.getLength() - 1) == '\r')
			line.removeLastChar();

		line.trim();

		if (line.isEmpty())
			continue;

		if (!sections.isInSection() && line.compare("<PingServers>") == 0)
			inPingServers = true;
		else if (inPingServers && line.compare("</PingServers>") == 0)
			inPingServers = false;
		else if (!sections.isInSection() && line.compare("<PingDuration>") == 0)
			inPingDuration = true;
		else if (inPingDuration && line.compare("</PingDuration>") == 0)
			inPingDuration = false;
		else if (!sections.isInSection() && line.compare("<QMMaps>") == 0)
			inQMMaps = true;
		else if (inQMMaps && line.compare("</QMMaps>") == 0)
			inQMMaps = false;
		else if (!sections.isInSection() && line.compare("<Manglers>") == 0)
			inManglers = true;
		else if (inManglers && line.compare("</Manglers>") == 0)
			inManglers = false;
		else if (!sections.isInSection() && line.compare("<QMBot>") == 0)
			inQMBot = true;
		else if (inQMBot && line.compare("</QMBot>") == 0)
			inQMBot = false;
		else if (!sections.isInSection() && line.compare("<VIP>") == 0)
			inVIP = true;
		else if (inVIP && line.compare("</VIP>") == 0)
			inVIP = false;
		else if (!sections.isInSection() && line.compare("<NAT>") == 0)
			inNAT = true;
		else if (inNAT && line.compare("</NAT>") == 0)
			inNAT = false;
		else if (!sections.isInSection() && line.compare("<Custom>") == 0)
			inCustom = true;
		else if (inCustom && line.compare("</Custom>") == 0)
			inCustom = false;
		else if (inVIP)
		{
			line.toLower();
			if (line.getLength())
			{
				Int val = atoi(line.str());
				if (val > 0)
					m_vip.insert(val);
			}
		}
		else if (inPingServers)
		{
			line.toLower();
			m_pingServers.push_back(line);
		}
		else if (inPingDuration)
		{
			line.toLower();
			AsciiString key, val;
			if (line.nextToken(&key, " ="))
			{
				if (key == "reps")
				{
					if (line.nextToken(&val, " ="))
						m_pingReps = atoi(val.str());
				}
				else if (key == "timeout")
				{
					if (line.nextToken(&val, " ="))
						m_pingTimeout = atoi(val.str());
				}
				else if (key == "low")
				{
					if (line.nextToken(&val, " ="))
						m_pingCutoffGood = atoi(val.str());
				}
				else if (key == "med")
				{
					if (line.nextToken(&val, " ="))
						m_pingCutoffBad = atoi(val.str());
				}
			}
		}
		else if (inManglers)
		{
			line.trim();
			line.toLower();
			AsciiString hostStr;
			AsciiString portStr;
			line.nextToken(&hostStr, ":");
			line.nextToken(&portStr, ":\n\r");
			if (hostStr.isNotEmpty() && portStr.isNotEmpty())
			{
				m_manglerHosts.push_back(hostStr);
				m_manglerPorts.push_back(atoi(portStr.str()));
			}
		}
		else if (inQMMaps)
		{
			line.toLower();
			AsciiString mapName;
			mapName.format("%s\\%s\\%s.map", TheMapCache->getMapDir().str(), line.str(), line.str());
			mapName = TheGameState->portableMapPathToRealMapPath(TheGameState->realMapPathToPortableMapPath(mapName));
			mapName.toLower();

			const MapMetaData *md = TheMapCache->findMap(mapName);
			if (md)
				m_qmMaps.push_back(mapName);
		}
		else if (inQMBot)
		{
			line.toLower();
			AsciiString key, val;
			if (line.nextToken(&key, " ="))
			{
				if (key == "id")
				{
					if (line.nextToken(&val, " ="))
						m_qmBotID = atoi(val.str());
				}
			}
		}
		else if (inNAT)
		{
			line.toLower();
			AsciiString key, val;
			if (line.nextToken(&key, " ="))
			{
				if (key == "retryinterval")
				{
					if (line.nextToken(&val, " ="))
						m_natRetryInterval = atoi(val.str());
				}
				else if (key == "manglerretries")
				{
					if (line.nextToken(&val, " ="))
						m_natMaxManglerRetries = atoi(val.str());
				}
				else if (key == "manglerinterval")
				{
					if (line.nextToken(&val, " ="))
						m_natManglerRetryInterval = atoi(val.str());
				}
				else if (key == "keepaliveinterval")
				{
					if (line.nextToken(&val, " ="))
						m_natKeepaliveInterval = atoi(val.str());
				}
				else if (key == "porttimeout")
				{
					if (line.nextToken(&val, " ="))
						m_natPortTimeout = atoi(val.str());
				}
				else if (key == "roundtimeout")
				{
					if (line.nextToken(&val, " ="))
						m_natRoundTimeout = atoi(val.str());
				}
			}
		}
		else if (inCustom)
		{
			line.toLower();
			AsciiString key, val;
			if (line.nextToken(&key, " =") && line.nextToken(&val, " ="))
			{
				if (key == "restricted")
					m_restrictGamesToLobby = atoi(val.str());
			}
		}
		else
		{
			m_leftoverConfig.concat(line);
			m_leftoverConfig.concat('\n');
		}
	}
}

// FUNCTION: BFME2 0x0054F4AF size=89 name=?create@GameSpyConfigInterface@@SAPAV1@VAsciiString@@@Z evidence=N:ledger tier=B hypothesis:K
GameSpyConfigInterface *GameSpyConfigInterface::create(AsciiString config)
{
	return new GameSpyConfig(config);
}
