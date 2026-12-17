// cl: /O1
// psdk
#include <winsock2.h>
#include "GameNetwork/Transport.h"
#include "Common/AsciiString.h"
#include "GameNetwork/udp.h"
#include "WWLib/systimer.h"
#include "GameNetwork/FirewallHelper.h"
UnsignedInt rva00581339ResolveIP(AsciiString ip);
unsigned int ComputeCRC(const unsigned char *data, unsigned int length, unsigned int crc);
// FUNCTION: BFME2 0x004D4A59 size=39 name=?clearBuffer_Rva004D4A59@Transport@@QAEXXZ evidence=?:placeholder
void TransportMessage::clear()
{
	m_crc = 0;
	for (Int i = 0; i < 0x400; ++i)
		m_data[i] = 0;
	m_length = 0;
	m_addr = 0;
	m_port = 0;
}

Transport::SocketEntry::SocketEntry() : m_udp(0)
{
}

// FUNCTION: BFME2 0x004D4A8E size=50 name=?encryptBuf@@YAXPAEH@Z evidence=N:ledger
// XOR each dword with a key that steps down per word, then put it in network order.
static void encryptBuf(UnsignedByte *buf, Int len)
{
	UnsignedInt key = 0x38D9B7D4;
	UnsignedInt *word = (UnsignedInt *)buf;
	for (Int i = 0; i < len / 4; i++)
	{
		*word ^= key;
		*word = htonl(*word);
		word++;
		key -= 0x7F39C50E;
	}
}

// FUNCTION: BFME2 0x004D4AC0 size=50 name=?decryptBuf@@YAXPAEH@Z evidence=N:ledger
// Undo encryptBuf: each dword to host order, then XOR with the same stepping key.
static inline void decryptBuf(UnsignedByte *buf, Int len)
{
	UnsignedInt key = 0x38D9B7D4;
	UnsignedInt *word = (UnsignedInt *)buf;
	for (Int i = 0; i < len / 4; i++)
	{
		*word = htonl(*word);
		*word = *word ^ key;
		word++;
		key -= 0x7F39C50E;
	}
}

// COMDAT 0x004494BA (retail emits it in the unit that destroys a Transport): shutdown, then the eight socket entries.
Transport::~Transport()
{
	Rva004D5496();
}

// FUNCTION: BFME2 0x004D4AF2 size=153 name=??0Transport@@QAE@XZ evidence=N:ledger
Transport::Transport()
	: m_unk0x40E00(true), m_localIP(0), m_unk0x40E08(false)
{
	m_statisticsSlot = 0;
	m_unk0x40E70 = 0;
	m_unk0x41144 = 0;
	for (Int i = 0; i < 128; ++i)
	{
		m_outBuffer[i].clear();
		m_inBuffer[i].clear();
	}
	for (Int i = 0; i < 30; ++i)
	{
		m_stats[0][i] = 0;
		m_stats[1][i] = 0;
		m_stats[2][i] = 0;
		m_stats[3][i] = 0;
		m_stats[4][i] = 0;
		m_stats[5][i] = 0;
	}
}

// FUNCTION: BFME2 0x004D4BA7 size=353 name=?doSend@Transport@@QAE_NXZ evidence=N:ledger
Bool Transport::doSend()
{
	Int firstSocket = 0;
	while (firstSocket < 8 && m_sockets[firstSocket].m_udp == 0)
		firstSocket++;
	if (firstSocket == 8)
		return false;

	UnsignedInt now = timeGetTime();
	if (m_unk0x40E70 + 1000 < now)
	{
		m_unk0x40E70 = now;
		m_statisticsSlot = (m_statisticsSlot + 1) % 30;
		m_stats[5][m_statisticsSlot] = 0;
		m_stats[2][m_statisticsSlot] = 0;
		m_stats[3][m_statisticsSlot] = 0;
		m_stats[0][m_statisticsSlot] = 0;
		m_stats[4][m_statisticsSlot] = 0;
		m_stats[1][m_statisticsSlot] = 0;
	}

	Bool allSent = true;
	for (Int slot = 0; slot < 128; slot++)
	{
		if (m_outBuffer[slot].m_length != 0)
		{
			UDP *udp = 0;
			if (m_unk0x40E00)
			{
				udp = m_sockets[0].m_udp;
			}
			else
			{
				for (Int target = 0; target < 8; target++)
				{
					if (m_sockets[target].m_udp != 0 && m_sockets[target].m_address.m_ip == m_outBuffer[slot].m_addr
						&& m_sockets[target].m_address.m_port == m_outBuffer[slot].m_port)
					{
						udp = m_sockets[target].m_udp;
						break;
					}
				}
			}
			if (udp == 0)
			{
				m_outBuffer[slot].m_length = 0;
				continue;
			}
			if (udp->Write((const char *)&m_outBuffer[slot], m_outBuffer[slot].m_length + 4, m_outBuffer[slot].m_addr, m_outBuffer[slot].m_port) > 0)
			{
				m_stats[5][m_statisticsSlot]++;
				m_stats[2][m_statisticsSlot] += m_outBuffer[slot].m_length + 4;
				m_outBuffer[slot].m_length = 0;
			}
			else
			{
				allSent = false;
			}
		}
	}
	return allSent;
}

// FUNCTION: BFME2 0x004D4D08 size=446 name=?doRecv@Transport@@QAE_NPAVRva00594DC0@@@Z evidence=N:ledger
Bool Transport::doRecv(Rva00594DC0 *receiver)
{
	Int firstSocket = 0;
	while (firstSocket < 8 && m_sockets[firstSocket].m_udp == 0)
		firstSocket++;
	if (firstSocket == 8)
		return false;

	Bool retval = false;
	sockaddr_in from;
	TransportMessage incomingMessage;
	SocketEntry *entry = m_sockets;
	Int remaining = 8;
	do
	{
		if (entry->m_udp != 0)
		{
			Int len;
			while ((len = entry->m_udp->Read((UnsignedByte *)&incomingMessage, sizeof(TransportMessage), &from)) > 0)
			{
				UnsignedShort receiverResult;
				if (receiver != 0 && ((FirewallHelperClass *)receiver)->rva005952C4(&incomingMessage, (UnsignedShort)len, &receiverResult))
					continue;
				decryptBuf((UnsignedByte *)&incomingMessage, len);
				incomingMessage.m_addr = ntohl(from.sin_addr.s_addr);
				incomingMessage.m_port = ntohs(from.sin_port);
				UnsignedInt messageLength = len - 4;
				incomingMessage.m_length = messageLength;
				if (messageLength <= 0 || messageLength > 0x400 || incomingMessage.m_crc != ComputeCRC(incomingMessage.m_data, messageLength, 0))
				{
					m_unk0x41144++;
					m_stats[4][m_statisticsSlot]++;
					m_stats[1][m_statisticsSlot] += len;
				}
				else
				{
					m_stats[3][m_statisticsSlot]++;
					m_stats[0][m_statisticsSlot] += len;
					for (Int ring = 0; ring < 128; ring++)
					{
						if (m_inBuffer[ring].m_length == 0)
						{
							memcpy(&m_inBuffer[ring], &incomingMessage, sizeof(TransportMessage));
							retval = true;
							break;
						}
					}
				}
			}
		}
		entry++;
	} while (--remaining);
	return retval;
}

// FUNCTION: BFME2 0x004D4EC6 size=180 name=?queueSend@Transport@@QAE_NPAUNetPacketAddress@@PBEH@Z evidence=N:ledger
Bool Transport::queueSend(NetPacketAddress *address, const UnsignedByte *data, Int length)
{
	if (data == NULL || (UnsignedInt)length > 0x1DC)
		return false;
	for (Int ring = 0; ring < 128; ring++)
	{
		if (m_outBuffer[ring].m_length == 0)
		{
			UnsignedInt crc = ComputeCRC(data, length, 0);
			m_outBuffer[ring].m_addr = address->m_ip;
			m_outBuffer[ring].m_port = address->m_port;
			m_outBuffer[ring].m_length = length;
			memcpy(m_outBuffer[ring].m_data, data, length);
			m_outBuffer[ring].m_crc = crc;
			encryptBuf((UnsignedByte *)&m_outBuffer[ring], length + 4);
			return true;
		}
	}
	return false;
}

// FUNCTION: BFME2 0x004D4F7A size=68 name=?rva004D4F7A@Transport@@QBEMXZ evidence=?:placeholder
Real Transport::getIncomingBytesPerSecond() const
{
	Real average = 0.0f;
	for (Int i = 0; i < 30; ++i)
	{
		if (i != m_statisticsSlot)
			average += m_stats[0][i];
	}
	return average * (1.0f / 29.0f);
}

// FUNCTION: BFME2 0x004D4FBE size=68 name=?rva004D4FBE@Transport@@QBEMXZ evidence=?:placeholder
Real Transport::getIncomingPacketsPerSecond() const
{
	Real average = 0.0f;
	for (Int i = 0; i < 30; ++i)
	{
		if (i != m_statisticsSlot)
			average += m_stats[3][i];
	}
	return average * (1.0f / 29.0f);
}

// FUNCTION: BFME2 0x004D5002 size=68 name=?rva004D5002@Transport@@QBEMXZ evidence=?:placeholder
Real Transport::getOutgoingBytesPerSecond() const
{
	Real average = 0.0f;
	for (Int i = 0; i < 30; ++i)
	{
		if (i != m_statisticsSlot)
			average += m_stats[2][i];
	}
	return average * (1.0f / 29.0f);
}

// FUNCTION: BFME2 0x004D5046 size=68 name=?rva004D5046@Transport@@QBEMXZ evidence=?:placeholder
Real Transport::getOutgoingPacketsPerSecond() const
{
	Real average = 0.0f;
	for (Int i = 0; i < 30; ++i)
	{
		if (i != m_statisticsSlot)
			average += m_stats[5][i];
	}
	return average * (1.0f / 29.0f);
}

// FUNCTION: BFME2 0x004D508A size=68 name=?rva004D508A@Transport@@QBEMXZ evidence=?:placeholder
Real Transport::getUnknownBytesPerSecond() const
{
	Real average = 0.0f;
	for (Int i = 0; i < 30; ++i)
	{
		if (i != m_statisticsSlot)
			average += m_stats[1][i];
	}
	return average * (1.0f / 29.0f);
}

// FUNCTION: BFME2 0x004D50CE size=68 name=?rva004D50CE@Rva004D50CE@@QAEMXZ evidence=?:placeholder
Real Transport::getUnknownPacketsPerSecond() const
{
	Real average = 0.0f;
	for (Int i = 0; i < 30; ++i)
	{
		if (i != m_statisticsSlot)
			average += m_stats[4][i];
	}
	return average * (1.0f / 29.0f);
}

// FUNCTION: BFME2 0x004D5112 size=33 name=?allowBroadcasts@Transport@@QAE_N_N@Z evidence=N:ledger
Bool Transport::allowBroadcasts(Bool allow)
{
	return m_sockets[0].m_udp != 0 && m_sockets[0].m_udp->AllowBroadcasts(allow) != 0;
}

// FUNCTION: BFME2 0x004D5133 size=116 name=?RemoveSocketForSlot@Transport@@QAEXG@Z evidence=N:ledger
void Transport::RemoveSocketForSlot(UnsignedShort slot)
{
	if (slot >= 8)
		return;
	UDP *udp = m_sockets[slot].m_udp;
	if (udp != 0)
	{
		Bool shared = false;
		for (Int i = 0; i < 8; ++i)
		{
			if (i != slot && udp == m_sockets[i].m_udp)
			{
				shared = true;
				break;
			}
		}
		if (!shared)
			delete udp;
		m_sockets[slot].m_udp = 0;
		m_sockets[slot].m_address = BfmeNetAddress();
	}
}

// FUNCTION: BFME2 0x004D51A7 size=70 name=?setSlotSocket@Transport@@QAEXPAXGPAH@Z evidence=N:ledger
void Transport::setSlotSocket(UDP *socket, UnsignedShort slot, const BfmeNetAddress *address)
{
	if (slot < 8)
	{
		RemoveSocketForSlot(slot);
		m_sockets[slot].m_udp = socket;
		m_sockets[slot].m_address = *address;
	}
}

// FUNCTION: BFME2 0x004D51ED size=44 name=?setDestAddrToSocket@Transport@@QAEXHPAX@Z evidence=N:ledger
void Transport::setDestAddrToSocket(Int slot, const BfmeNetAddress *address)
{
	if ((UnsignedShort)slot < 8)
	{
		m_sockets[(UnsignedShort)slot].m_address = *address;
	}
}

// FUNCTION: BFME2 0x004D5219 size=412 name=?init@Transport@@QAE_NPBUTransportAddress@@@Z evidence=N:ledger
Bool Transport::init(const TransportAddress *address)
{
	if (!m_unk0x40E08)
	{
		WSADATA wsaData;
		Int startupError = WSAStartup(0x202, &wsaData);
		if (startupError != 0)
			return false;
		if (LOBYTE(wsaData.wVersion) != 2 || HIBYTE(wsaData.wVersion) != 2)
		{
			WSACleanup();
			return false;
		}
		m_unk0x40E08 = true;
	}
	m_unk0x40E00 = true;
	for (Int slot = 0; slot < 8; slot++)
		RemoveSocketForSlot(slot);
	m_sockets[0].m_udp = new UDP();
	if (m_sockets[0].m_udp == 0)
		return false;

	Int bindResult = -1;
	UnsignedInt startTime = timeGetTime();
	const TransportAddress *bindTo = address;
	do
	{
		if (timeGetTime() - startTime >= 1000)
			break;
		bindResult = m_sockets[0].m_udp->Bind(bindTo->m_ip, bindTo->m_port);
	} while (bindResult != 0);
	if (bindResult != 0)
	{
		::delete m_sockets[0].m_udp;
		m_sockets[0].m_udp = 0;
		return false;
	}

	m_sockets[0].m_address = BfmeNetAddress();
	{
		UnsignedShort localPort;
		m_sockets[0].m_udp->getLocalAddr(m_localIP, localPort);
	}
	for (Int i = 0; i < 128; ++i)
	{
		m_outBuffer[i].m_length = 0;
		m_inBuffer[i].m_length = 0;
	}
	for (Int i = 0; i < 30; ++i)
	{
		m_stats[0][i] = 0;
		m_stats[2][i] = 0;
		m_stats[1][i] = 0;
		m_stats[3][i] = 0;
		m_stats[5][i] = 0;
		m_stats[4][i] = 0;
		m_unk0x41144 = 0;
	}
	m_statisticsSlot = 0;
	m_unk0x40E70 = timeGetTime();
	return true;
}

// FUNCTION: BFME2 0x004D53B5 size=225 name=?rva004D53B5@Transport@@QAE_NPAX@Z evidence=?:placeholder
Bool Transport::rva004D53B5(UnsignedInt localIP)
{
	if (!m_unk0x40E08)
	{
		WSADATA wsaData;
		Int startupError = WSAStartup(0x202, &wsaData);
		if (startupError != 0)
			return false;
		if (LOBYTE(wsaData.wVersion) != 2 || HIBYTE(wsaData.wVersion) != 2)
		{
			WSACleanup();
			return false;
		}
		m_unk0x40E08 = true;
	}
	m_unk0x40E00 = false;
	m_localIP = localIP;
	for (Int slot = 0; slot < 8; slot++)
		RemoveSocketForSlot(slot);
	for (Int i = 0; i < 128; ++i)
	{
		m_outBuffer[i].m_length = 0;
		m_inBuffer[i].m_length = 0;
	}
	for (Int i = 0; i < 30; ++i)
	{
		m_stats[0][i] = 0;
		m_stats[2][i] = 0;
		m_stats[1][i] = 0;
		m_stats[3][i] = 0;
		m_stats[5][i] = 0;
		m_stats[4][i] = 0;
		m_unk0x41144 = 0;
	}
	m_statisticsSlot = 0;
	m_unk0x40E70 = timeGetTime();
	return true;
}

// FUNCTION: BFME2 0x004D5496 size=43 name=?Rva004D5496@Transport@@QAEXXZ evidence=?:placeholder
void Transport::Rva004D5496()
{
	for (Int slot = 0; slot < 8; ++slot)
		RemoveSocketForSlot(slot);
	if (m_unk0x40E08)
	{
		WSACleanup();
		m_unk0x40E08 = false;
	}
}

// FUNCTION: BFME2 0x004D54C1 size=115 name=?update@Transport@@QAE_NPAVRva00594DC0@@@Z evidence=N:ledger
// Receive and send each pass; a socket reporting ADDRNOTAVAIL after a failed pass fails the update.
Bool Transport::update(Rva00594DC0 *receiver)
{
	Bool ok = true;
	if (!doRecv(receiver))
	{
		for (Int i = 0; i < 8; ++i)
		{
			if (m_sockets[i].m_udp && m_sockets[i].m_udp->GetStatus() == UDP::ADDRNOTAVAIL)
			{
				ok = false;
				break;
			}
		}
	}
	if (!doSend())
	{
		for (Int i = 0; i < 8; ++i)
		{
			if (m_sockets[i].m_udp && m_sockets[i].m_udp->GetStatus() == UDP::ADDRNOTAVAIL)
			{
				ok = false;
				break;
			}
		}
	}
	return ok;
}

// FUNCTION: BFME2 0x004D5534 size=95 name=?init@Transport@@QAE_NVAsciiString@@G@Z evidence=N:ledger
Bool Transport::init(AsciiString ip, UnsignedShort port)
{
	TransportAddress address;
	address.m_ip = rva00581339ResolveIP(ip);
	address.m_port = port;
	return init(&address);
}

