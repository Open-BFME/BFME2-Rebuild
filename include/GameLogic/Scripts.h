// Scripts.h: map-script data. Only Parameter so far.
// Parameter target facts: ctor 0x003B333A (Parameter(ParameterType, Int)) stores
// the type +0x00, clears the initialized byte +0x04, stores the int +0x08, and
// zeroes the real +0x0C, the string +0x10, the coordinate +0x14..+0x1C and the
// two words at +0x20/+0x24 (getStatus 0x00579696 returns them as BitFlags<45>).
// That is Zero Hour's member order. No vtable. getCoord3D 0x003B27BB copies
// +0x14 only when the type is 0x10, Zero Hour's COORD3D.
// Size not measured yet (the allocator is a pool), so there is no size check.
#pragma once
#ifndef BFME2_SCRIPTS_H
#define BFME2_SCRIPTS_H

#include "Common/GameType.h"
#include "Common/AsciiString.h"
#include "Common/Coord3D.h"
#include "Common/BitFlags.h"

class DataChunkOutput;
class DataChunkInput;
struct DataChunkInfo;

enum { MAX_PARMS = 12 };		// Zero Hour's Scripts.h value; ScriptAction 0x003B43CC and Template 0x003B276B loop over twelve

class Parameter
{
public:
	enum ParameterType
	{
		INT = 0,				// the values follow the parameter types ScriptEngine::initConditionTemplates and initActionTemplates store; 0-28 are Zero Hour's
		REAL,
		SCRIPT,
		TEAM,					// ScriptEngine::checkConditionsForTeamNames 0x002062A8 (cmp [parameter],3; Zero Hour's numbering)
		COUNTER,
		FLAG,
		COMPARISON,
		WAYPOINT,
		BOOLEAN,
		TRIGGER_AREA,
		TEXT_STRING,
		SIDE,					// ParseConditionDataChunk 0x003B6D92 (0xB): the side parameter it adds to old SKIRMISH_SPECIAL_POWER_READY conditions
		SOUND,
		SCRIPT_SUBROUTINE,
		UNIT,
		OBJECT_TYPE,				// ParseConditionDataChunk 0x003B6D92 (0xF)
		COORD3D,				// getCoord3D 0x003B27BB
		ANGLE,
		TEAM_STATE,
		RELATION,
		AI_MOOD,
		DIALOG,
		MUSIC,
		MOVIE,
		WAYPOINT_PATH,
		LOCALIZED_TEXT,
		BRIDGE,
		KIND_OF_PARAM,				// WriteParameter 0x003B3A38 (0x1B) turns the kind-of bit index into its name
		ATTACK_PRIORITY_SET,
		PALANTIR_EVENT_TYPE,			// BFME 2's insertion (the PALANTIR_EVENT action); Zero Hour's types from here on are one higher
		RADAR_EVENT_TYPE,
		SPECIAL_POWER,
		SCIENCE,
		UPGRADE,
		COMMANDBUTTON_ABILITY,
		BOUNDARY,
		BUILDABLE,
		SURFACES_ALLOWED,			// ParseConditionDataChunk 0x003B6D92 (0x25): the parameter added to old chunks
		SHAKE_INTENSITY,
		COMMAND_BUTTON,
		FONT_NAME,
		OBJECT_STATUS,				// ReadParameter 0x003B5CA1 (0x29) turns the status name into a bit index
		COMMANDBUTTON_ALL_ABILITIES,
		SKIRMISH_WAYPOINT_PATH,
		COLOR,
		EMOTICON,
		OBJECT_PANEL_FLAG,
		FACTION_NAME,
		OBJECT_LIST,				// Zero Hour's OBJECT_TYPE_LIST slot: the list the OBJECTLIST_ADDOBJECTTYPE/REMOVEOBJECTTYPE actions edit (descriptive name)
		REVEALNAME,
		SCIENCE_AVAILABILITY,
		CAMERA,					// Zero Hour's LEFT_OR_RIGHT slot; MOVE_CAMERA_TO's target, "Camera '%s'" in Parameter::getUiText (descriptive name)
		PERCENT,
		// The rest are BFME 2's. Their names are descriptive, from the template texts and Parameter::getUiText.
		SPLINE_PATH_PAD,			// "Spline Path Pad: %s"
		UNIT_REFERENCE,				// "UnitRef '%s'"
		TEAM_REFERENCE,				// "TeamRef '%s'"
		NEAR_OR_FAR,				// "near" / "far"
		MATH_OPERATION,				// "Add" / "Subtract" / "Multiply" / "Divide" (COUNTER_MATH_COUNTER, COUNTER_MATH_VALUE)
		MODEL_CONDITION,			// "ModelCondition State: %s"
		SOUND_TYPE,				// "Sound '%s'" like SOUND; the sound-type actions (SOUND_DISABLE_TYPE and the rest) take it
		REVERB_ROOM_TYPE,			// "Reverb Room Type: %s"
		OBJECT_TYPE_LIST,			// 0x3D: what ParseConditionDataChunk turns an OBJECT_TYPE parameter into when the template's slot has this type (Zero Hour's name for the special case; BFME 2's number)
		HERO_SELECT_BUTTON,			// HERO_SELECT_BUTTON_FLASH's button
		EMOTION,				// "Emotion: %s"
		CAMERA_ANIMATION,			// "camera animation '%s'"
		THREAT_TYPE = 66,			// SET_COUNTER_TO_THREAT_FINDER_THREAT: "the threat at <threat finder> of <this>" (65 has no template)
		THREAT_FINDER,				// "ThreatFinder: %s"
		STANCE,					// "Stance: %s"
		ARMY_REFERENCE,				// the living-world army an action reads (LIVING_WORLD_ORDER_ARMY_MOVE_TO_ADJACENT_REGION)
		ARMY_REFERENCE_TO_SET,			// the army reference an action sets (LIVING_WORLD_SET_ARMY_REF_TO_HERO_ARMY_BY_INDEX)
		REGION_REFERENCE,			// the living-world region an action or condition reads (LIVING_WORLD_IS_REGION_REF_BOUND)
		REGION_REFERENCE_TO_SET,		// the region reference an action sets (LIVING_WORLD_SET_REGION_REF_TO_ARMY_REGION)
		PLAYER_REFERENCE,			// the living-world player an action reads
		PLAYER_REFERENCE_TO_SET,		// the player reference an action sets (LIVING_WORLD_SET_PLAYER_REF_BY_TEMPLATE)
		PLAYER_TEMPLATE,			// "a player with player template <this>"
		EVA_EVENT,				// "EVA Event: %s"
		NOTIFICATION_BOX_TYPE			// DISPLAY_NOTIFICATION_BOX's "popup notification box of type <this>"; getUiText's switch ends at 77
	};

	enum				// the comparison values a COMPARISON parameter stores in its Int (Zero Hour's numbering; ScriptEngine::evaluateCounter 0x00208F61's six cases)
	{
		LESS_THAN = 0,
		LESS_EQUAL,
		EQUAL,
		GREATER_EQUAL,
		GREATER,
		NOT_EQUAL
	};

	Parameter(ParameterType type, Int val = 0) throw();	// 0x003B333A (COMDAT; no exception state around it at its callers 0x003B4343/0x003B4A94)

	ParameterType getParameterType() const { return m_paramType; }
	Int getInt() const { return m_int; }
	Real getReal() const { return m_real; }
	const AsciiString &getString() const { return m_string; }
	void getCoord3D(Coord3D *coord) const;		// 0x003B27BB
	void convertToObjectTypeList();			// 0x003B27F8 (OBJECT_TYPE becomes OBJECT_TYPE_LIST; map: checkAndSet@Rva0034FF50)
	void friend_setString(AsciiString string);	// 0x00333B02 (Zero Hour's setter: m_string = string)
	AsciiString getUiText() const;				// 0x003B4B1D
	void WriteParameter(DataChunkOutput &chunkWriter);	// 0x003B3A38
	static Parameter *ReadParameter(DataChunkInput &file);	// 0x003B5CA1

protected:
	void setCoord3D(const Coord3D *coord);		// 0x003B27E2 (protected, 0x003B27E2 copies only when the type is COORD3D)

public:

	ParameterType m_paramType;		// +0x00
	Bool m_initialized;			// +0x04
	Int m_int;				// +0x08
	Real m_real;				// +0x0C
	AsciiString m_string;			// +0x10
	Coord3D m_coord;			// +0x14
	BitFlags<45> m_objectStatus;		// +0x20 (getStatus 0x00579696; the implicit operator= 0x003B270F copies it as two words)
};

class ObjectTypes;
// Fills outObjectTypes from a script parameter: a single type name, or the named
// list ScriptEngine::getObjectTypes finds. cdecl, 0x00566E6C.
void Script_objectTypesFromParam(Parameter *pTypeParm, ObjectTypes *outObjectTypes);

// The UI hook names the shell passes to the script engine (Scripts.cpp).
extern char *TheShellHookNames[];

#endif
